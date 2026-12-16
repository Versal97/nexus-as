(() => {
  const root = document.getElementById('versalWorkspace');
  if (!root) return;

  const select = root.querySelector('#versalWorkspaceSelect');
  const titleInput = root.querySelector('#versalWorkspaceTitle');
  const goalInput = root.querySelector('#versalWorkspaceGoal');
  const createButton = root.querySelector('#versalWorkspaceCreate');
  const taskInput = root.querySelector('#versalWorkspaceTask');
  const taskButton = root.querySelector('#versalWorkspaceAddTask');
  const list = root.querySelector('#versalWorkspaceRecords');
  const status = root.querySelector('#versalWorkspaceStatus');
  const deleteButton = root.querySelector('#versalWorkspaceDelete');
  let activeProjectId = '';
  let requestSequence = 0;

  const storageRead = key => { try { return window.localStorage.getItem(key); } catch { return null; } };
  const storageWrite = (key, value) => { try { window.localStorage.setItem(key, value); } catch {} };
  const storageDelete = key => { try { window.localStorage.removeItem(key); } catch {} };
  const sessionId = () => storageRead('nexus_session_id') || 'default';
  const activeKey = () => 'versal_active_project_' + sessionId();
  const config = () => ({
    server: (storageRead('nexus_server') || 'https://nexus-ai-api-5zcj.onrender.com').replace(/\/+$/, ''),
    token: storageRead('nexus_token') || ''
  });
  const setStatus = (message, error = false) => {
    status.textContent = message;
    status.dataset.state = error ? 'error' : 'ok';
  };
  async function request(path, options = {}) {
    const { server, token } = config();
    if (!token) throw new Error('Сначала подключи сервер в профиле VERSAL.');
    const response = await fetch(server + path, {
      ...options,
      headers: {
        Authorization: 'Bearer ' + token,
        ...(options.body ? { 'Content-Type': 'application/json' } : {}),
        ...(options.headers || {})
      },
      cache: 'no-store'
    });
    let data = {};
    try { data = await response.json(); } catch {}
    if (!response.ok) throw new Error(data.detail || 'Ошибка API: HTTP ' + response.status);
    return data;
  }
  function renderRecords(records = []) {
    list.replaceChildren();
    if (!records.length) {
      const empty = document.createElement('p');
      empty.className = 'versal-workspace-empty';
      empty.textContent = 'Пока нет задач и заметок. Добавь первую задачу ниже.';
      list.append(empty);
      return;
    }
    for (const record of records) {
      const row = document.createElement('div');
      row.className = 'versal-workspace-record';
      const label = document.createElement('span');
      label.textContent = (record.status === 'done' ? '✓ ' : '• ') + record.title;
      const state = document.createElement('small');
      state.textContent = record.status === 'done' ? 'Готово' : record.status === 'in_progress' ? 'В работе' : 'Открыта';
      row.append(label, state);
      list.append(row);
    }
  }
  async function loadProject(projectId) {
    if (!projectId) {
      activeProjectId = '';
      storageDelete(activeKey());
      renderRecords([]);
      taskInput.disabled = true;
      taskButton.disabled = true;
      deleteButton.disabled = true;
      setStatus('Выбери проект, чтобы подключить его память к диалогу.');
      return;
    }
    const seq = ++requestSequence;
    const data = await request('/v1/workspaces/' + encodeURIComponent(projectId) + '?session_id=' + encodeURIComponent(sessionId()));
    if (seq !== requestSequence) return;
    activeProjectId = projectId;
    storageWrite(activeKey(), projectId);
    renderRecords(data.records || []);
    taskInput.disabled = false;
    taskButton.disabled = false;
    deleteButton.disabled = false;
    setStatus('Память проекта подключена к ответам VERSAL.');
  }
  async function refresh() {
    try {
      const data = await request('/v1/workspaces?session_id=' + encodeURIComponent(sessionId()));
      const previous = storageRead(activeKey()) || '';
      select.replaceChildren(new Option('Без проекта', ''));
      for (const project of data.items || []) {
        select.add(new Option(project.title + ' · ' + (project.record_count || 0), project.id));
      }
      const selected = (data.items || []).some(item => item.id === previous) ? previous : '';
      select.value = selected;
      await loadProject(selected);
      if (!data.items?.length) setStatus('Создай проект: VERSAL будет учитывать его цели и задачи.');
    } catch (error) {
      setStatus(error.message || 'Не удалось загрузить проекты.', true);
    }
  }
  createButton.addEventListener('click', async () => {
    const title = titleInput.value.trim();
    if (!title) { setStatus('Введи название проекта.', true); titleInput.focus(); return; }
    createButton.disabled = true;
    try {
      const project = await request('/v1/workspaces', {
        method: 'POST',
        body: JSON.stringify({ session_id: sessionId(), title, goal: goalInput.value.trim() })
      });
      titleInput.value = '';
      goalInput.value = '';
      await refresh();
      select.value = project.id;
      await loadProject(project.id);
    } catch (error) {
      setStatus(error.message || 'Не удалось создать проект.', true);
    } finally { createButton.disabled = false; }
  });
  select.addEventListener('change', async () => {
    try { await loadProject(select.value); }
    catch (error) { setStatus(error.message || 'Не удалось открыть проект.', true); }
  });
  taskButton.addEventListener('click', async () => {
    const title = taskInput.value.trim();
    if (!activeProjectId || !title) { setStatus('Выбери проект и введи задачу.', true); return; }
    taskButton.disabled = true;
    try {
      await request('/v1/workspaces/' + encodeURIComponent(activeProjectId) + '/records', {
        method: 'POST',
        body: JSON.stringify({ session_id: sessionId(), record_type: 'task', title, status: 'open' })
      });
      taskInput.value = '';
      await loadProject(activeProjectId);
    } catch (error) {
      setStatus(error.message || 'Не удалось сохранить задачу.', true);
    } finally { taskButton.disabled = !activeProjectId; }
  });
  deleteButton.addEventListener('click', async () => {
    if (!activeProjectId || !window.confirm('Удалить проект и все его записи?')) return;
    deleteButton.disabled = true;
    try {
      await request('/v1/workspaces/' + encodeURIComponent(activeProjectId) + '?session_id=' + encodeURIComponent(sessionId()), { method: 'DELETE' });
      storageDelete(activeKey());
      activeProjectId = '';
      await refresh();
    } catch (error) {
      setStatus(error.message || 'Не удалось удалить проект.', true);
    } finally { deleteButton.disabled = !activeProjectId; }
  });
  window.versalWorkspaceSessionChanged = refresh;
  refresh();
})();
