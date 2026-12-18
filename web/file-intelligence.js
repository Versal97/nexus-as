(() => {
  'use strict';
  const ACCEPTED = new Set(['pdf','docx','txt','md','csv','xlsx','pptx','zip']);
  const MAX_FILE = 40 * 1024 * 1024;
  const MAX_LIBRARY = 200 * 1024 * 1024;
  const DB_NAME = 'versal-file-intelligence';
  const STORE = 'documents';
  const $ = (s, root=document) => root.querySelector(s);
  let dbPromise;
  let previewUrl = '';

  function openDb() {
    if (dbPromise) return dbPromise;
    dbPromise = new Promise((resolve, reject) => {
      if (!('indexedDB' in window)) return reject(new Error('В этом браузере локальная библиотека файлов недоступна.'));
      const request = indexedDB.open(DB_NAME, 1);
      request.onupgradeneeded = () => {
        const db = request.result;
        if (!db.objectStoreNames.contains(STORE)) db.createObjectStore(STORE, {keyPath:'id'});
      };
      request.onsuccess = () => resolve(request.result);
      request.onerror = () => reject(request.error || new Error('Не удалось открыть локальную библиотеку.'));
    });
    return dbPromise;
  }
  async function transaction(mode, action) {
    const db = await openDb();
    return new Promise((resolve,reject) => {
      const tx = db.transaction(STORE, mode);
      const store = tx.objectStore(STORE);
      let value;
      try { value = action(store); } catch (e) { reject(e); return; }
      tx.oncomplete = () => resolve(value?.result);
      tx.onerror = () => reject(tx.error || new Error('Ошибка локального хранилища.'));
      tx.onabort = () => reject(tx.error || new Error('Операция отменена.'));
    });
  }
  const getAll = () => transaction('readonly', s => s.getAll());
  const getOne = id => transaction('readonly', s => s.get(id));
  const put = doc => transaction('readwrite', s => s.put(doc));
  const remove = id => transaction('readwrite', s => s.delete(id));
  const fmtSize = n => n < 1024*1024 ? (n/1024).toFixed(1)+' КБ' : (n/1024/1024).toFixed(1)+' МБ';
  const ext = name => (name.split('.').pop() || '').toLowerCase();
  const safeText = value => String(value ?? '');

  function buildUi() {
    if ($('#versalFileWorkbench')) return;
    const style = document.createElement('link');
    style.rel = 'stylesheet'; style.href = './file-intelligence.css?v=1';
    document.head.append(style);
    const trigger = document.createElement('button');
    trigger.type='button'; trigger.id='versalFileWorkbenchOpen'; trigger.className='attach-photo';
    trigger.textContent='▤'; trigger.title='Открыть библиотеку и просмотрщик файлов';
    trigger.setAttribute('aria-label','Открыть библиотеку файлов');
    const attach = $('#attachFile');
    if (attach?.parentNode) attach.parentNode.insertBefore(trigger, attach.nextSibling);
    const panel = document.createElement('section');
    panel.id='versalFileWorkbench'; panel.className='vfi-panel'; panel.hidden=true;
    panel.setAttribute('role','dialog'); panel.setAttribute('aria-modal','true'); panel.setAttribute('aria-labelledby','vfiTitle');
    panel.innerHTML = '<header class="vfi-head"><div><div class="vfi-kicker">VERSAL AI</div><h2 id="vfiTitle">Работа с файлами</h2><p>Локальная библиотека · просмотр · анализ в чате</p></div><button type="button" class="vfi-close" aria-label="Закрыть">×</button></header><div class="vfi-actions"><button type="button" class="vfi-primary" data-action="pick">＋ Добавить файлы</button><button type="button" data-action="refresh">Обновить</button></div><p class="vfi-note">Файлы хранятся в этом браузере на этом устройстве. В облако они отправляются только после нажатия «Отправить» в чате. Лимит: 40 МБ на файл, до 200 МБ в локальной библиотеке.</p><div class="vfi-columns"><div class="vfi-library"><h3>Мои файлы</h3><div class="vfi-list" data-role="list"></div></div><div class="vfi-view"><h3 data-role="preview-title">Предварительный просмотр</h3><div class="vfi-preview" data-role="preview"><p class="vfi-empty">Выбери документ, чтобы открыть его здесь.</p></div></div></div><footer class="vfi-foot"><span data-role="status" role="status" aria-live="polite">Готово к работе.</span><button type="button" class="vfi-primary" data-action="analyze" disabled>Отправить выбранные в чат</button></footer>';
    document.body.append(panel);
    trigger.addEventListener('click', () => { panel.hidden=false; refreshLibrary(); });
    $('.vfi-close',panel).addEventListener('click',()=>{panel.hidden=true; clearPreview();});
    panel.addEventListener('click', async event => {
      const button=event.target.closest('button[data-action],button[data-doc]');
      if(!button)return;
      const action=button.dataset.action;
      try {
        if(action==='pick') $('#chatFileInput')?.click();
        if(action==='refresh') await refreshLibrary();
        if(action==='analyze') attachSelectedAndSend();
        if(button.dataset.archivePreview) {
          const doc=await getOne(button.dataset.archiveDoc);
          if(!doc)throw new Error('Исходный архив не найден в библиотеке.');
          await previewArchiveMember(doc,button.dataset.archivePreview);
        }
        if(button.dataset.archiveMember) {
          const doc=await getOne(button.dataset.archiveDoc);
          if(!doc)throw new Error('Исходный архив не найден в библиотеке.');
          await downloadArchiveMember(doc,button.dataset.archiveMember);
        }
        if(button.dataset.doc) {
          const doc=await getOne(button.dataset.doc);
          if(!doc)return;
          if(button.dataset.op==='preview') await showPreview(doc);
          if(button.dataset.op==='extract') await extractOfflineDocument(doc);
          if(button.dataset.op==='download') downloadDoc(doc);
          if(button.dataset.op==='delete') {
            if(!window.confirm('Удалить «'+doc.name+'» из локальной библиотеки этого устройства?')) return;
            await remove(doc.id); clearPreview(); await refreshLibrary(); status('Файл удалён с этого устройства.');
          }
          if(button.dataset.op==='select') {
            const input=$('#chatFileInput');
            const dt=new DataTransfer();
            Array.from(input?.files||[]).forEach(f=>dt.items.add(f));
            dt.items.add(new File([doc.blob],doc.name,{type:doc.type||'application/octet-stream',lastModified:doc.modified||Date.now()}));
            input.files=dt.files; updateSelectedStatus();
            $('.vfi-foot [data-action="analyze"]',panel).disabled=false;
            status('Файл добавлен в сообщение. Напиши вопрос в чате и нажми «Отправить».');
          }
        }
      } catch(error) { status(error.message||'Не удалось выполнить операцию.'); }
    });
    $('#chatFileInput')?.addEventListener('change', async () => {
      updateSelectedStatus();
      const files=Array.from($('#chatFileInput').files||[]);
      if(!files.length)return;
      // Open the workbench immediately after a file is selected. On iPhone,
      // selecting a file and attaching it to chat must not be the same action.
      const panel=$('#versalFileWorkbench');
      if(panel)panel.hidden=false;
      let saved=0;
      let firstPreview=null;
      const rejected=[];
      for(const file of files) {
        const extension=ext(file.name);
        if(!ACCEPTED.has(extension)){rejected.push(file.name+': формат не поддерживается');continue;}
        if(!file.size){rejected.push(file.name+': файл пустой');continue;}
        if(file.size>MAX_FILE){rejected.push(file.name+': больше 40 МБ');continue;}
        try {
          const all=await getAll();
          const used=all.reduce((sum,d)=>sum+(d.size||0),0);
          const existing=all.find(d=>d.name===file.name&&d.size===file.size&&d.modified===file.lastModified);
          if(existing) { saved++; if(!firstPreview)firstPreview=existing; continue; }
          if(used+file.size>MAX_LIBRARY) { status('Библиотека заполнена (лимит 200 МБ). Файл останется прикреплённым к текущему сообщению, но не будет сохранён в библиотеке.'); continue; }
          const doc={id:crypto.randomUUID(),name:file.name,size:file.size,type:file.type,modified:file.lastModified,added:Date.now(),blob:file};
          await put(doc);
          saved++;
          if(!firstPreview)firstPreview=doc;
        } catch(error) { status('Не удалось сохранить файл локально: '+(error.message||'ошибка хранилища')); }
      }
      await refreshLibrary();
      if(firstPreview){
        try{await showPreview(firstPreview);}
        catch(error){status('Файл сохранён, но предпросмотр не удался: '+(error.message||'ошибка просмотра'));}
      }
      if(rejected.length)status('Не удалось открыть: '+rejected.join('; '));
      else if(saved&&!firstPreview)status('Файл сохранён. Выбери «Просмотр» в списке библиотеки.');
    });
    $('#chatFileInput')?.addEventListener('change',()=>{ $('.vfi-foot [data-action="analyze"]',panel).disabled=!($('#chatFileInput')?.files?.length); });
  }
  function status(message){ const el=$('#versalFileWorkbench [data-role="status"]'); if(el)el.textContent=message; }
  function clearPreview(){ if(previewUrl){URL.revokeObjectURL(previewUrl);previewUrl='';} const el=$('#versalFileWorkbench [data-role="preview"]');if(el)el.replaceChildren(Object.assign(document.createElement('p'),{className:'vfi-empty',textContent:'Выбери документ, чтобы открыть его здесь.'})); }
  function updateSelectedStatus(){
    const files=Array.from($('#chatFileInput')?.files||[]);
    const statusEl=$('#attachedFileStatus');
    if(statusEl)statusEl.textContent=files.length?'📎 '+files.length+' файл(ов): '+files.map(f=>f.name+' · '+fmtSize(f.size)).join('; '):'';
    const button=$('#attachFile');
    if(button){button.classList.toggle('has-attachment',files.length>0);button.title=files.length?'Выбрано файлов: '+files.length:'Прикрепить файлы';}
  }
  async function refreshLibrary(){
    const list=$('#versalFileWorkbench [data-role="list"]'); if(!list)return;
    try{
      const docs=(await getAll()).sort((a,b)=>(b.added||0)-(a.added||0));
      list.replaceChildren();
      if(!docs.length){const empty=document.createElement('p');empty.className='vfi-empty';empty.textContent='Пока нет сохранённых файлов. Добавь файл через скрепку или кнопку выше.';list.append(empty);}
      docs.forEach(doc=>{
        const item=document.createElement('article');item.className='vfi-item';
        const meta=document.createElement('div');meta.className='vfi-meta';
        const name=document.createElement('strong');name.textContent=doc.name;
        const info=document.createElement('span');info.textContent=ext(doc.name).toUpperCase()+' · '+fmtSize(doc.size);
        meta.append(name,info);
        const actions=document.createElement('div');actions.className='vfi-item-actions';
        const actionsForDoc=[['preview','Просмотр'],['extract','Извлечь текст'],['select','В чат'],['download','Скачать'],['delete','Удалить']];
        actionsForDoc.forEach(([op,label])=>{
          const b=document.createElement('button');b.type='button';b.dataset.doc=doc.id;b.dataset.op=op;b.textContent=label;actions.append(b);
        });
        item.append(meta,actions);list.append(item);
      });
      const total=docs.reduce((sum,d)=>sum+(d.size||0),0);
      const count=document.createElement('p');count.className='vfi-storage';count.textContent=docs.length+' файлов · '+fmtSize(total)+' из 200 МБ';list.append(count);
    }catch(error){list.textContent=error.message||'Локальная библиотека недоступна.';}
  }
  async function showPreview(doc){
    clearPreview();
    const root=$('#versalFileWorkbench [data-role="preview"]');
    const title=$('#versalFileWorkbench [data-role="preview-title"]'); if(title)title.textContent=doc.name;
    const extension=ext(doc.name);
    if(extension==='pdf'){
      previewUrl=URL.createObjectURL(doc.blob);
      const tools=document.createElement('div');tools.className='vfi-pdf-actions';
      const openLink=document.createElement('a');openLink.href=previewUrl;openLink.target='_blank';openLink.rel='noopener';openLink.textContent='Открыть PDF отдельно';openLink.className='vfi-pdf-open';
      tools.append(openLink);root.append(tools);
      const frame=document.createElement('iframe');frame.className='vfi-pdf';frame.src=previewUrl+'#toolbar=1&navpanes=0';frame.title='Предпросмотр PDF';frame.setAttribute('loading','eager');root.append(frame);
      status('PDF загружен. Если встроенное окно Safari пустое, нажми «Открыть PDF отдельно».');
    } else if(['txt','md','csv'].includes(extension)){
      const reader=new FileReader();
      reader.onload=()=>{if(!root.isConnected)return;const value=safeText(reader.result);if(extension==='csv')renderCsv(root,value);else{const pre=document.createElement('pre');pre.className='vfi-text';pre.textContent=value.slice(0,200000);root.append(pre);}};
      reader.onerror=()=>status('Не удалось прочитать файл.');
      reader.readAsText(doc.blob);
      status('Текст загружается в просмотрщик.');
    } else if(extension==='zip'){
      await previewZipDocument(doc,root);
    } else if(['docx','xlsx','pptx'].includes(extension)){
      await previewOfficeDocument(doc,root,extension);
    } else {
      const info=document.createElement('div');info.className='vfi-office';
      const icon=document.createElement('div');icon.className='vfi-file-icon';icon.textContent=extension.toUpperCase();
      const text=document.createElement('p');text.textContent='Для этого формата нет встроенного просмотрщика. Оригинал можно скачать и отправить в чат для анализа.';
      const download=document.createElement('button');download.type='button';download.textContent='Скачать оригинал';download.addEventListener('click',()=>downloadDoc(doc));
      info.append(icon,text,download);root.append(info);
      status('Оригинал сохранён без изменений.');
    }
  }
  async function previewZipDocument(doc,root){
    if(typeof getServer!=='function'||typeof getToken!=='function')throw new Error('Не удалось получить настройки подключения. Обнови страницу и войди в VERSAL.');
    const server=getServer().replace(/\/+$/,'');
    const token=getToken();
    if(!token)throw new Error('Для просмотра ZIP войди в аккаунт VERSAL.');
    status('Безопасно изучаю содержимое ZIP-архива…');
    const form=new FormData();form.append('file',doc.blob,doc.name);
    const response=await fetch(server+'/v1/documents/archive/preview',{method:'POST',headers:{Authorization:'Bearer '+token},body:form,cache:'no-store'});
    const data=await response.json().catch(()=>({}));
    if(!response.ok)throw new Error(data.detail||('Ошибка просмотра ZIP: HTTP '+response.status));
    if(!root.isConnected)return;
    const summary=document.createElement('p');summary.className='vfi-note';
    summary.textContent='Найдено документов: '+data.count+' · Распакованный размер: '+fmtSize(data.expanded_bytes||0)+'. Показаны только безопасные поддерживаемые форматы.';
    root.append(summary);
    (data.entries||[]).forEach(entry=>{
      const card=document.createElement('article');card.className='vfi-archive-entry';
      const heading=document.createElement('h4');heading.textContent=entry.name;
      const meta=document.createElement('p');meta.className='vfi-note';meta.textContent=entry.format.toUpperCase()+' · '+fmtSize(entry.size);
      card.append(heading,meta);
      if(entry.preview){
        const preview=document.createElement('pre');preview.className='vfi-text';preview.textContent=entry.preview;card.append(preview);
      }
      if(entry.format==='pdf'){
        const view=document.createElement('button');view.type='button';view.textContent='Просмотреть PDF';view.dataset.archivePreview=entry.name;view.dataset.archiveDoc=doc.id;card.append(view);
      }
      const extract=document.createElement('button');extract.type='button';extract.textContent='Извлечь файл';extract.dataset.archiveMember=entry.name;extract.dataset.archiveDoc=doc.id;card.append(extract);
      root.append(card);
    });
    status('Архив открыт. Можно просматривать содержимое и извлекать отдельные файлы.');
  }
  async function previewArchiveMember(doc,memberPath){
    const form=new FormData();form.append('file',doc.blob,doc.name);form.append('member_path',memberPath);
    const response=await fetch(getServer().replace(/\/+$/,'')+'/v1/documents/archive/extract',{method:'POST',headers:{Authorization:'Bearer '+getToken()},body:form,cache:'no-store'});
    if(!response.ok){const data=await response.json().catch(()=>({}));throw new Error(data.detail||('Ошибка просмотра PDF: HTTP '+response.status));}
    const blob=await response.blob();const url=URL.createObjectURL(blob);
    const root=$('#vfi-preview');if(!root)return;
    if(previewUrl)URL.revokeObjectURL(previewUrl);
    previewUrl=url;root.replaceChildren();
    const frame=document.createElement('iframe');frame.className='vfi-pdf';frame.src=url+'#toolbar=1&navpanes=0';frame.title=memberPath;frame.setAttribute('loading','eager');root.append(frame);
    status('PDF из архива открыт в просмотрщике. Если Safari не покажет его, извлеки файл отдельно.');
  }
  async function downloadArchiveMember(doc,memberPath){
    if(typeof getServer!=='function'||typeof getToken!=='function')throw new Error('Не удалось получить настройки подключения.');
    const form=new FormData();form.append('file',doc.blob,doc.name);form.append('member_path',memberPath);
    const response=await fetch(getServer().replace(/\/+$/,'')+'/v1/documents/archive/extract',{method:'POST',headers:{Authorization:'Bearer '+getToken()},body:form,cache:'no-store'});
    if(!response.ok){const data=await response.json().catch(()=>({}));throw new Error(data.detail||('Ошибка извлечения: HTTP '+response.status));}
    const blob=await response.blob();
    const name=memberPath.split('/').pop()||'extracted-file';
    const url=URL.createObjectURL(blob);const link=document.createElement('a');link.href=url;link.download=name;document.body.append(link);link.click();link.remove();setTimeout(()=>URL.revokeObjectURL(url),30000);
    status('Файл извлечён из ZIP и подготовлен к скачиванию: '+name);
  }
  async function previewOfficeDocument(doc,root,extension){
    if(typeof getServer!=='function'||typeof getToken!=='function')throw new Error('Не удалось получить настройки подключения. Обнови страницу и войди в VERSAL.');
    const server=getServer().replace(/\/+$/,'');
    const token=getToken();
    if(!token)throw new Error('Для просмотра офисного документа войди в аккаунт VERSAL.');
    status('Безопасно извлекаю текст документа для предпросмотра…');
    const form=new FormData();
    form.append('file',doc.blob,doc.name);
    const response=await fetch(server+'/v1/documents/preview',{method:'POST',headers:{Authorization:'Bearer '+token},body:form,cache:'no-store'});
    const data=await response.json().catch(()=>({}));
    if(!response.ok)throw new Error(data.detail||('Ошибка предпросмотра: HTTP '+response.status));
    if(!root.isConnected)return;
    renderOfficePreview(root,data.text||'',extension);
    status('Предпросмотр готов. Извлечено символов: '+(data.characters||0)+'. ИИ и генерация ответа не запускались.');
  }
  function renderOfficePreview(root,value,extension){
    const text=String(value||'');
    if(!text.trim()){
      const empty=document.createElement('p');empty.className='vfi-empty';empty.textContent='В документе не найден текст для предпросмотра.';root.append(empty);return;
    }
    if(extension==='xlsx'){
      let section=null,table=null,rowCount=0;
      text.split(/\r?\n/).forEach(line=>{
        if(/^\[Лист \d+\]$/.test(line)){
          section=document.createElement('section');section.className='vfi-office-section';
          const heading=document.createElement('h4');heading.textContent=line.slice(1,-1);section.append(heading);
          table=document.createElement('table');table.className='vfi-table';section.append(table);root.append(section);rowCount=0;return;
        }
        if(!section||rowCount>=500)return;
        const tr=document.createElement('tr');
        line.split(' | ').slice(0,30).forEach(value=>{const cell=document.createElement('td');cell.textContent=value;tr.append(cell);});
        table.append(tr);rowCount++;
      });
      
const note=document.createElement('p');note.className='vfi-note';note.textContent='Показаны первые 500 строк на лист. Форматирование, формулы без сохранённых значений, диаграммы и изображения не входят в текстовый предпросмотр.';root.append(note);
      return;
    }
    if(extension==='pptx'){
      text.split(/\r?\n/).filter(Boolean).forEach(line=>{
        const match=line.match(/^\[Слайд (\d+)\]\s*(.*)$/);
        const card=document.createElement('article');card.className='vfi-slide';
        const heading=document.createElement('h4');heading.textContent=match?'Слайд '+match[1]:'Содержимое';
        const body=document.createElement('p');body.textContent=match?match[2]:line;
        card.append(heading,body);root.append(card);
      });
      const note=document.createElement('p');note.className='vfi-note';note.textContent='Показан извлечённый текст слайдов. Изображения, диаграммы, анимация и оформление не отображаются.';root.append(note);
      return;
    }
    text.split(/\r?\n/).filter(line=>line.trim()).forEach(line=>{
      const paragraph=document.createElement('p');paragraph.className='vfi-office-paragraph';paragraph.textContent=line;root.append(paragraph);
    });
  }
  function renderCsv(root,text){
    const rows=[];let row=[],cell='',quoted=false;
    for(let i=0;i<text.length&&rows.length<501;i++){
      const ch=text[i];
      if(ch==='"'&&quoted&&text[i+1]==='"'){cell+='"';i++;}
      else if(ch==='"')quoted=!quoted;
      else if((ch===','||ch===';'||ch==='\t')&&!quoted){row.push(cell);cell='';}
      else if((ch==='\n'||ch==='\r')&&!quoted){row.push(cell);rows.push(row);row=[];cell='';if(ch==='\r'&&text[i+1]==='\n')i++;}
      else cell+=ch;
    }
    if(cell||row.length){row.push(cell);rows.push(row);}
    const table=document.createElement('table');table.className='vfi-table';
    rows.slice(0,501).forEach((values,index)=>{const tr=document.createElement('tr');values.slice(0,30).forEach(value=>{const td=document.createElement(index===0?'th':'td');td.textContent=value;tr.append(td);});table.append(tr);});
    root.append(table);
    const note=document.createElement('p');note.className='vfi-note';note.textContent='Показаны первые 500 строк и до 30 столбцов. Полный файл можно отправить VERSAL для анализа.';root.append(note);
  }
  async function extractOfflineDocument(doc){
    const extension=ext(doc.name);
    if(extension==='pdf'){
      status('Офлайн-извлечение PDF пока не поддерживается. Можно отправить PDF в чат для отдельного анализа.');
      return;
    }
    if(!['txt','md','docx','csv','xlsx','pptx','zip'].includes(extension)){
      status('Этот формат не поддерживается офлайн-извлекателем.');
      return;
    }
    if(typeof getServer!=='function'||typeof getToken!=='function'){
      throw new Error('Не удалось получить настройки подключения. Обнови страницу и войди в VERSAL.');
    }
    const token=getToken();
    if(!token)throw new Error('Для офлайн-извлечения войди в аккаунт VERSAL.');
    const sessionId=localStorage.getItem('nexus_session_id')||'';
    if(!sessionId)throw new Error('Не найден активный диалог. Обнови страницу и повтори.');
    const base=getServer().replace(/\/+$/,'');
    status('Сохраняю выбранный документ в защищённую библиотеку диалога…');
    const form=new FormData();
    form.append('session_id',sessionId);
    form.append('file',doc.blob,doc.name);
    const upload=await fetch(base+'/v1/files',{method:'POST',headers:{Authorization:'Bearer '+token},body:form,cache:'no-store'});
    const stored=await upload.json().catch(()=>({}));
    if(!upload.ok)throw new Error(stored.detail||('Не удалось сохранить файл: HTTP '+upload.status));
    status('Файл сохранён. Выполняю локальное извлечение текста без AI-провайдера…');
    const response=await fetch(base+'/v1/files/'+encodeURIComponent(stored.id)+'/extract',{headers:{Authorization:'Bearer '+token},cache:'no-store'});
    const result=await response.json().catch(()=>({}));
    if(!response.ok)throw new Error(result.detail||('Ошибка извлечения: HTTP '+response.status));
    const root=$('#versalFileWorkbench [data-role="preview"]');
    const title=$('#versalFileWorkbench [data-role="preview-title"]');
    if(title)title.textContent=doc.name+' — извлечённый текст';
    if(root){
      clearPreview();
      const pre=document.createElement('pre');pre.className='vfi-text';
      pre.textContent=String(result.text||'').slice(0,100000);
      root.append(pre);
      const transfer=document.createElement('button');transfer.type='button';transfer.className='vfi-action';transfer.textContent='Добавить текст в сообщение';
      transfer.addEventListener('click',()=>{
        const field=document.querySelector('#message');
        if(!field){status('Поле сообщения не найдено.');return;}
        const heading='\n\n[Извлечённый текст: '+doc.name+']\n';
        const content=String(result.text||'');
        field.value=(field.value?field.value+'\n':'')+heading+content;
        field.dispatchEvent(new Event('input',{bubbles:true}));
        field.focus();
        status('Текст добавлен в поле сообщения. Нажми «Отправить», чтобы передать его VERSAL.');
      });
      root.append(transfer);
      const note=document.createElement('p');note.className='vfi-note';
      note.textContent='Извлечено символов: '+(result.characters||0)+' · Офлайн-обработка · Запросов к AI-провайдерам: 0 · Содержимое не исполнялось.';
      root.append(note);
      if(Array.isArray(result.files)&&result.files.some(item=>item.status==='pdf_text_extraction_not_available')){
        const warning=document.createElement('p');warning.className='vfi-note';warning.textContent='Некоторые PDF-файлы внутри ZIP пропущены: для них нужен отдельный анализатор.';root.append(warning);
      }
    }
    status('Извлечение завершено. Текст готов к просмотру; AI-провайдер не использовался.');
  }
  function downloadDoc(doc){
    const url=URL.createObjectURL(doc.blob);const a=document.createElement('a');a.href=url;a.download=doc.name;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),30000);
  }
  function attachSelectedAndSend(){
    const input=$('#chatFileInput');if(!input?.files?.length){status('Сначала выбери файлы.');return;}
    const field=$('#message');if(field&&!field.value.trim())field.value='Проанализируй прикреплённые файлы. Сначала опиши содержимое каждого, затем выполни подробный анализ и ответь на мои вопросы.';
    $('#versalFileWorkbench').hidden=true;
    $('#send')?.click();
  }
  if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',buildUi,{once:true});else buildUi();
})();