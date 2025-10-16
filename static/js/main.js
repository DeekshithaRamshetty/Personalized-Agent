let userData = null;
let agentData = null;
let sessions = [];
let currentSessionId = null;
let sidebarOpen = true;
let isWaitingForResponse = false;

function setStatus(message) {
    document.getElementById('status').textContent = message;
}

function showStep(stepId) {
    const steps = ['usernameStep', 'newUserStep', 'agentSelectionStep', 'createAgentStep'];
    steps.forEach(id => {
        document.getElementById(id).classList.add('hidden');
    });
    document.getElementById(stepId).classList.remove('hidden');
}

async function checkUser() {
    const username = document.getElementById('username').value.trim();
    if (!username) {
        alert('Please enter your name');
        return;
    }

    setStatus('Checking user...');
    try {
        const response = await fetch('/initialize', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({username})
        });

        const data = await response.json();
        
        if (data.status === 'existing_user_with_agents') {
            userData = data.user_data;
            displayAgents(data.agents, data.has_more, data.total_agents, 1, Math.ceil(data.total_agents / 3));
            showStep('agentSelectionStep');
            setStatus(`Welcome back, ${username}! Select an agent or create new.`);
        } else if (data.status === 'existing_user_no_agents') {
            userData = data.user_data;
            showStep('createAgentStep');
            setStatus('No existing agents found. Creating a new agent.');
        } else if (data.status === 'new_user') {
            showStep('newUserStep');
            setStatus('Username not found. Please provide additional details.');
        }
    } catch (error) {
        setStatus('Error: ' + error.message);
    }
}

async function createUser() {
    const username = document.getElementById('username').value.trim();
    const age = document.getElementById('age').value;
    const gender = document.getElementById('gender').value;

    if (!username || !age || !gender) {
        alert('Please fill all fields');
        return;
    }

    setStatus('Creating profile...');
    try {
        const response = await fetch('/create_user', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({username, age, gender})
        });

        const data = await response.json();
        if (data.status === 'success') {
            userData = data.user_data;
            showStep('createAgentStep');
            setStatus('Profile created! Now create your agent');
        }
    } catch (error) {
        setStatus('Error: ' + error.message);
    }
}

let currentPage = 1;
let totalPages = 1;
let totalAgents = 0;

function displayAgents(agents, hasMore = false, total = 0, currentPageNum = 1, totalPagesNum = 1) {
    const agentList = document.getElementById('agentList');
    agentList.innerHTML = '';
    
    currentPage = currentPageNum;
    totalPages = totalPagesNum;
    totalAgents = total;
    
    // Add title as in original logic
    const title = document.createElement('h4');
    title.textContent = `Existing agents (${total}):`;
    title.style.color = '#000080';
    title.style.marginBottom = '10px';
    agentList.appendChild(title);
    
    agents.forEach((agent, index) => {
        const div = document.createElement('div');
        div.className = 'agent-item';
        div.style.display = 'flex';
        div.style.justifyContent = 'space-between';
        div.style.alignItems = 'center';
        
        const nameSpan = document.createElement('span');
        const globalIndex = (currentPage - 1) * 3 + index + 1;
        nameSpan.textContent = `${globalIndex}. ${agent.name}`;
        nameSpan.onclick = () => selectAgent(agent.id);
        nameSpan.style.cursor = 'pointer';
        nameSpan.style.flex = '1';
        
        const deleteBtn = document.createElement('button');
        deleteBtn.textContent = 'Delete';
        deleteBtn.className = 'btn';
        deleteBtn.style.fontSize = '12px';
        deleteBtn.style.padding = '5px 10px';
        deleteBtn.style.marginLeft = '10px';
        deleteBtn.onclick = (e) => {
            e.stopPropagation();
            deleteAgent(agent.id, agent.name);
        };
        
        div.appendChild(nameSpan);
        div.appendChild(deleteBtn);
        agentList.appendChild(div);
    });
    
    // Add pagination controls if more than 3 agents
    if (totalPages > 1) {
        const paginationDiv = document.createElement('div');
        paginationDiv.style.display = 'flex';
        paginationDiv.style.justifyContent = 'center';
        paginationDiv.style.alignItems = 'center';
        paginationDiv.style.gap = '10px';
        paginationDiv.style.marginTop = '15px';
        
        // Previous button
        const prevBtn = document.createElement('button');
        prevBtn.textContent = '‹';
        prevBtn.className = 'btn';
        prevBtn.style.fontSize = '16px';
        prevBtn.style.padding = '8px 12px';
        prevBtn.disabled = currentPage === 1;
        prevBtn.onclick = () => loadAgentPage(currentPage - 1);
        paginationDiv.appendChild(prevBtn);
        
        // Page info
        const pageInfo = document.createElement('span');
        pageInfo.textContent = `${currentPage} / ${totalPages}`;
        pageInfo.style.fontSize = '14px';
        pageInfo.style.color = '#666';
        paginationDiv.appendChild(pageInfo);
        
        // Next button
        const nextBtn = document.createElement('button');
        nextBtn.textContent = '›';
        nextBtn.className = 'btn';
        nextBtn.style.fontSize = '16px';
        nextBtn.style.padding = '8px 12px';
        nextBtn.disabled = currentPage === totalPages;
        nextBtn.onclick = () => loadAgentPage(currentPage + 1);
        paginationDiv.appendChild(nextBtn);
        
        agentList.appendChild(paginationDiv);
    }
}

async function loadAgentPage(page) {
    try {
        const response = await fetch('/get_agents', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({page: page})
        });
        
        const data = await response.json();
        if (response.ok) {
            displayAgents(data.agents, data.has_more, data.total_agents, data.current_page, data.total_pages);
        } else {
            alert('Error loading agents: ' + (data.error || 'Unknown error'));
        }
    } catch (error) {
        alert('Error loading agents: ' + error.message);
    }
}

async function selectAgent(agentId) {
    setStatus('Loading agent...');
    try {
        const response = await fetch('/select_agent', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({agent_id: agentId, user_data: userData})
        });

        const data = await response.json();
        if (data.status === 'success') {
            agentData = data.agent_data;
            startChat();
        }
    } catch (error) {
        setStatus('Error: ' + error.message);
    }
}

function showCreateAgent() {
    showStep('createAgentStep');
    setStatus('Creating a new agent.');
}

async function createAgent() {
    const agentName = document.getElementById('agentName').value.trim();
    const agentCharacter = document.getElementById('agentCharacter').value.trim();
    const modelName = document.getElementById('modelName').value;

    if (!agentName || !agentCharacter) {
        alert('Please fill all fields');
        return;
    }

    setStatus('Creating agent... This may take a moment');
    try {
        const response = await fetch('/create_agent', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({
                agent_name: agentName,
                agent_character: agentCharacter,
                model_name: modelName,
                user_data: userData
            })
        });

        const data = await response.json();
        if (data.status === 'success') {
            agentData = data.agent_data;
            startChat();
        }
    } catch (error) {
        setStatus('Error: ' + error.message);
    }
}

function startChat() {
    document.getElementById('setupSection').style.display = 'none';
    document.getElementById('chatSection').style.display = 'flex';
    const sidebar = document.getElementById('sidebar');
    sidebar.style.display = 'block';
    document.querySelector('.header').style.display = 'none';
    document.querySelector('.container').style.marginTop = '0';
    
    // Initialize sidebar based on screen size
    const mainContent = document.querySelector('.main-content');
    const inputSection = document.querySelector('.input-section');
    const isMobile = window.innerWidth <= 768;
    
    if (isMobile) {
        // Mobile layout - sidebar hidden by default
        sidebar.classList.remove('show');
        mainContent.classList.remove('sidebar-open', 'sidebar-collapsed');
        inputSection.classList.remove('sidebar-collapsed', 'sidebar-hidden');
    } else {
        // Desktop layout - sidebar open by default
        sidebar.classList.add('show');
        mainContent.classList.add('sidebar-open');
    }
    
    document.getElementById('agentNameDisplay').textContent = agentData.agent_username;
    const displayName = userData.username.length > 12 ? userData.username.substring(0, 12) + '...' : userData.username;
    document.getElementById('userGreeting').textContent = `Hello ${displayName} 😊`;
    
    // Clear chat and start fresh
    document.getElementById('chatDisplay').innerHTML = '';
    
    // Add welcome message
    addMessage('agent', `Hello ${userData.username}! I'm ${agentData.agent_username}, your personalized AI assistant. How can I help you today?`);
    
    document.getElementById('messageInput').focus();
    currentSessionId = null;
    loadSessions();
}

function addMessage(sender, message, messageId = null) {
    const chatDisplay = document.getElementById('chatDisplay');
    const messageDiv = document.createElement('div');
    messageDiv.className = `message ${sender}`;
    if (messageId) {
        messageDiv.setAttribute('data-message-id', messageId);
    }
    
    const senderDiv = document.createElement('div');
    senderDiv.className = 'message-sender';
    senderDiv.textContent = sender === 'user' ? 'You' : (sender === 'agent' ? agentData.agent_username : 'System');
    
    const contentDiv = document.createElement('div');
    contentDiv.className = 'message-content';
    const formattedMessage = message.replace(/\\n/g, '\n');
    contentDiv.innerHTML = marked.parse(formattedMessage);
    
    messageDiv.appendChild(senderDiv);
    messageDiv.appendChild(contentDiv);
    chatDisplay.appendChild(messageDiv);
    
    chatDisplay.scrollTop = chatDisplay.scrollHeight;
}

async function sendMessage() {
    const messageInput = document.getElementById('messageInput');
    const sendBtn = document.querySelector('.send-btn');
    const message = messageInput.value.trim();
    
    if (!message || isWaitingForResponse) return;
    
    // Disable input and button
    isWaitingForResponse = true;
    messageInput.disabled = true;
    sendBtn.disabled = true;
    messageInput.placeholder = 'Waiting for response...';
    
    messageInput.value = '';
    addMessage('user', message);
    
    // Show loading
    addMessage('system', 'Thinking...');
    
    try {
        const response = await fetch('/chat', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({message})
        });

        const data = await response.json();
        
        // Remove loading message
        const chatDisplay = document.getElementById('chatDisplay');
        chatDisplay.removeChild(chatDisplay.lastChild);
        
        if (data.response) {
            addMessage('agent', data.response);
            // Update current session ID and reload sessions
            if (data.session_id && data.session_id !== currentSessionId) {
                currentSessionId = data.session_id;
                loadSessions();
            }
        } else {
            addMessage('system', 'Error: ' + (data.error || 'Unknown error'));
        }
    } catch (error) {
        // Remove loading message
        const chatDisplay = document.getElementById('chatDisplay');
        chatDisplay.removeChild(chatDisplay.lastChild);
        addMessage('system', 'Error: ' + error.message);
    } finally {
        // Re-enable input and button
        isWaitingForResponse = false;
        messageInput.disabled = false;
        sendBtn.disabled = false;
        messageInput.placeholder = 'Type your message...';
        messageInput.focus();
    }
}

function handleKeyPress(event) {
    if (event.key === 'Enter' && !event.shiftKey && !isWaitingForResponse) {
        event.preventDefault();
        sendMessage();
    }
}

async function loadSessions() {
    try {
        const response = await fetch('/sessions');
        const data = await response.json();
        if (data.sessions) {
            sessions = data.sessions;
            displaySessions();
        }
    } catch (error) {
        console.error('Error loading sessions:', error);
        // Show error in sidebar
        const sessionList = document.getElementById('sessionList');
        sessionList.innerHTML = '<div class="error-message">Error loading conversations</div>';
    }
}

function displaySessions(filteredSessions = null) {
    const sessionList = document.getElementById('sessionList');
    sessionList.innerHTML = '';
    
    const sessionsToShow = filteredSessions || sessions;
    
    sessionsToShow.forEach(session => {
        const div = document.createElement('div');
        div.className = `session-item ${session.session_id === currentSessionId ? 'active' : ''}`;
        div.style.display = 'flex';
        div.style.justifyContent = 'space-between';
        div.style.alignItems = 'center';
        
        const textSpan = document.createElement('span');
        const pinnedIcon = session.pinned ? '📌 ' : '';
        textSpan.textContent = pinnedIcon + session.session_name;
        textSpan.onclick = () => loadConversation(session.session_id);
        textSpan.style.cursor = 'pointer';
        textSpan.style.flex = '1';
        
        const menuBtn = document.createElement('button');
        menuBtn.textContent = '⋮';
        menuBtn.style.background = 'none';
        menuBtn.style.border = 'none';
        menuBtn.style.fontSize = '16px';
        menuBtn.style.cursor = 'pointer';
        menuBtn.style.padding = '5px';
        menuBtn.onclick = (e) => {
            e.stopPropagation();
            showSessionMenu(e, session);
        };
        
        div.appendChild(textSpan);
        div.appendChild(menuBtn);
        sessionList.appendChild(div);
    });
}

function filterSessions() {
    // Don't filter if in global search mode
    if (isSearchMode) return;
    
    const searchTerm = document.getElementById('searchInput').value.toLowerCase();
    
    if (!searchTerm) {
        displaySessions();
        return;
    }
    
    const filteredSessions = sessions.filter(session => {
        const sessionName = session.session_name.toLowerCase();
        return sessionName.includes(searchTerm);
    });
    
    displaySessions(filteredSessions);
}

function showSessionMenu(event, session) {
    // Close any existing menus
    const existingMenus = document.querySelectorAll('.session-menu.show');
    existingMenus.forEach(menu => menu.classList.remove('show'));
    
    const menu = document.createElement('div');
    menu.className = 'session-menu';
    
    const pinnedCount = sessions.filter(s => s.pinned).length;
    const pinOption = session.pinned 
        ? {text: 'Unpin', icon: 'fas fa-thumbtack', action: () => unpinSession(session), class: 'pin'}
        : pinnedCount < 3 
            ? {text: 'Pin to top', icon: 'fas fa-thumbtack', action: () => pinSession(session), class: 'pin'}
            : null;
    
    const options = [
        {text: 'Rename', icon: 'fas fa-edit', action: () => renameSession(session), class: 'rename'},
        pinOption,
        {divider: true},
        {text: 'Delete', icon: 'fas fa-trash', action: () => deleteSession(session), class: 'delete'}
    ].filter(option => option !== null);
    
    options.forEach(option => {
        if (option.divider) {
            const divider = document.createElement('div');
            divider.className = 'menu-divider';
            menu.appendChild(divider);
        } else {
            const item = document.createElement('div');
            item.className = `menu-item ${option.class}`;
            item.innerHTML = `<i class="${option.icon}"></i><span>${option.text}</span>`;
            item.onclick = (e) => {
                e.stopPropagation();
                option.action();
                menu.classList.remove('show');
                setTimeout(() => menu.remove(), 200);
            };
            menu.appendChild(item);
        }
    });
    
    // Position menu relative to the button
    const buttonRect = event.target.getBoundingClientRect();
    menu.style.position = 'fixed';
    menu.style.left = (buttonRect.left - 10) + 'px';
    menu.style.top = (buttonRect.bottom + 5) + 'px';
    
    document.body.appendChild(menu);
    
    // Show menu with animation
    setTimeout(() => menu.classList.add('show'), 10);
    
    // Close menu when clicking outside
    setTimeout(() => {
        document.addEventListener('click', function closeMenu(e) {
            if (!menu.contains(e.target)) {
                menu.classList.remove('show');
                setTimeout(() => {
                    if (document.body.contains(menu)) {
                        document.body.removeChild(menu);
                    }
                }, 200);
                document.removeEventListener('click', closeMenu);
            }
        });
    }, 100);
}

async function renameSession(session) {
    const newName = prompt('Enter new name:', session.session_name);
    if (newName && newName !== session.session_name) {
        try {
            const response = await fetch('/rename_session', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({session_id: session.session_id, new_name: newName})
            });
            
            const result = await response.json();
            if (response.ok && result.status === 'success') {
                loadSessions();
            } else {
                alert('Error renaming session: ' + (result.error || 'Unknown error'));
            }
        } catch (error) {
            alert('Error renaming session: ' + error.message);
        }
    }
}

async function pinSession(session) {
    try {
        const response = await fetch('/pin_session', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({session_id: session.session_id})
        });
        
        const result = await response.json();
        if (response.ok && result.status === 'success') {
            loadSessions();
        } else {
            alert('Error pinning session: ' + (result.error || 'Unknown error'));
        }
    } catch (error) {
        alert('Error pinning session: ' + error.message);
    }
}

async function unpinSession(session) {
    try {
        const response = await fetch('/unpin_session', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({session_id: session.session_id})
        });
        
        const result = await response.json();
        if (response.ok && result.status === 'success') {
            loadSessions();
        } else {
            alert('Error unpinning session: ' + (result.error || 'Unknown error'));
        }
    } catch (error) {
        alert('Error unpinning session: ' + error.message);
    }
}

async function deleteSession(session) {
    if (confirm('Are you sure you want to delete this conversation?')) {
        try {
            const response = await fetch('/delete_session', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({session_id: session.session_id})
            });
            if (response.ok) {
                if (currentSessionId === session.session_id) {
                    startNewChat();
                }
                loadSessions();
            }
        } catch (error) {
            alert('Error deleting session: ' + error.message);
        }
    }
}

async function loadConversation(sessionId) {
    return loadConversationWithMessage(sessionId, null);
}

async function loadConversationWithMessage(sessionId, targetMessageId = null) {
    // Show loading state
    const chatDisplay = document.getElementById('chatDisplay');
    chatDisplay.innerHTML = '<div class="loading-spinner"><i class="fas fa-spinner fa-spin"></i> Loading conversation...</div>';
    
    try {
        const response = await fetch(`/conversation/${sessionId}`);
        
        if (!response.ok) {
            throw new Error(`HTTP ${response.status}`);
        }
        
        const data = await response.json();
        
        // Clear loading and display messages
        chatDisplay.innerHTML = '';
        currentSessionId = sessionId;
        
        if (data.messages && data.messages.length > 0) {
            data.messages.forEach(msg => {
                addMessage(msg.role, msg.message, msg.id);
            });
            
            // Scroll to specific message if provided
            if (targetMessageId) {
                setTimeout(() => scrollToMessage(targetMessageId), 100);
            }
        } else {
            addMessage('system', 'No messages in this conversation.');
        }
        
        // Update session display
        displaySessions();
        
    } catch (error) {
        chatDisplay.innerHTML = '<div class="error-message"><i class="fas fa-exclamation-triangle"></i> Error loading conversation. Please try again.</div>';
        console.error('Error loading conversation:', error);
    }
}

function scrollToMessage(messageId) {
    const targetMessage = document.querySelector(`[data-message-id="${messageId}"]`);
    if (targetMessage) {
        // Remove any existing highlights
        document.querySelectorAll('.message.search-highlight').forEach(msg => {
            msg.classList.remove('search-highlight');
        });
        
        // Add highlight to target message
        targetMessage.classList.add('search-highlight');
        
        // Scroll to message
        targetMessage.scrollIntoView({
            behavior: 'smooth',
            block: 'center'
        });
        
        // Remove highlight after 3 seconds
        setTimeout(() => {
            targetMessage.classList.remove('search-highlight');
        }, 3000);
    }
}

// Keep the old loadSession for backward compatibility
async function loadSession(sessionId) {
    return loadConversation(sessionId);
}

async function startNewChat() {
    let retries = 3;
    while (retries > 0) {
        try {
            const response = await fetch('/clear_session', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'}
            });
            
            if (!response.ok) {
                throw new Error(`HTTP ${response.status}`);
            }
            
            currentSessionId = null;
            document.getElementById('chatDisplay').innerHTML = '';
            addMessage('agent', `Hello ${userData.username}! I'm ${agentData.agent_username}, your personalized AI assistant. How can I help you today?`);
            displaySessions();
            return;
        } catch (error) {
            retries--;
            if (retries === 0) {
                console.error('Error starting new chat:', error);
                currentSessionId = null;
                document.getElementById('chatDisplay').innerHTML = '';
                addMessage('agent', `Hello ${userData.username}! I'm ${agentData.agent_username}, your personalized AI assistant. How can I help you today?`);
                displaySessions();
            } else {
                await new Promise(resolve => setTimeout(resolve, 500));
            }
        }
    }
}

async function deleteAgent(agentId, agentName) {
    if (confirm(`Are you sure you want to delete agent "${agentName}"? This will delete all associated chat history.`)) {
        try {
            const response = await fetch('/delete_agent', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({agent_id: agentId})
            });

            const data = await response.json();
            if (data.status === 'success') {
                location.reload();
            } else {
                alert('Error deleting agent: ' + (data.error || 'Unknown error'));
            }
        } catch (error) {
            alert('Error deleting agent: ' + error.message);
        }
    }
}

function toggleChatSearch() {
    const searchContainer = document.getElementById('chatSearchContainer');
    const searchInput = document.getElementById('chatSearchInput');
    
    if (searchContainer.style.display === 'none') {
        searchContainer.style.display = 'flex';
        searchInput.focus();
    } else {
        closeChatSearch();
    }
}

function closeChatSearch() {
    const searchContainer = document.getElementById('chatSearchContainer');
    const searchInput = document.getElementById('chatSearchInput');
    
    searchContainer.style.display = 'none';
    searchInput.value = '';
    clearChatHighlights();
}

function searchInChat() {
    const searchTerm = document.getElementById('chatSearchInput').value.toLowerCase().trim();
    const messages = document.querySelectorAll('.message');
    
    clearChatHighlights();
    
    if (!searchTerm) return;
    
    messages.forEach(message => {
        const messageContent = message.querySelector('.message-content');
        if (messageContent && messageContent.textContent.toLowerCase().includes(searchTerm)) {
            message.classList.add('highlight');
        }
    });
}

function clearChatHighlights() {
    const highlightedMessages = document.querySelectorAll('.message.highlight');
    highlightedMessages.forEach(message => {
        message.classList.remove('highlight');
    });
}

let sidebarCollapsed = false;

function toggleSidebar() {
    const sidebar = document.getElementById('sidebar');
    const mainContent = document.querySelector('.main-content');
    const inputSection = document.querySelector('.input-section');
    const toggleBtn = document.querySelector('.sidebar-toggle-btn i');
    
    // Check if mobile
    const isMobile = window.innerWidth <= 768;
    
    if (isMobile) {
        // Mobile sidebar toggle
        if (sidebar.classList.contains('show')) {
            sidebar.classList.remove('show');
        } else {
            sidebar.classList.add('show');
        }
    } else {
        // Desktop sidebar toggle
        sidebarCollapsed = !sidebarCollapsed;
        
        if (sidebarCollapsed) {
            sidebar.classList.add('collapsed');
            mainContent.classList.remove('sidebar-open');
            mainContent.classList.add('sidebar-collapsed');
            inputSection.classList.add('sidebar-collapsed');
            inputSection.classList.remove('sidebar-hidden');
            toggleBtn.className = 'fas fa-chevron-right';
        } else {
            sidebar.classList.remove('collapsed');
            mainContent.classList.add('sidebar-open');
            mainContent.classList.remove('sidebar-collapsed');
            inputSection.classList.remove('sidebar-collapsed');
            inputSection.classList.remove('sidebar-hidden');
            toggleBtn.className = 'fas fa-bars';
        }
    }
}

// Close mobile sidebar when clicking outside
document.addEventListener('click', function(event) {
    const sidebar = document.getElementById('sidebar');
    const toggleBtn = document.querySelector('.sidebar-toggle-btn');
    const isMobile = window.innerWidth <= 768;
    
    if (isMobile && sidebar && sidebar.classList.contains('show')) {
        if (!sidebar.contains(event.target) && !toggleBtn.contains(event.target)) {
            sidebar.classList.remove('show');
        }
    }
});

// Handle window resize to adjust sidebar behavior
window.addEventListener('resize', function() {
    const sidebar = document.getElementById('sidebar');
    const mainContent = document.querySelector('.main-content');
    const inputSection = document.querySelector('.input-section');
    const isMobile = window.innerWidth <= 768;
    
    if (sidebar && mainContent && inputSection) {
        if (isMobile) {
            // Switch to mobile layout
            sidebar.classList.remove('collapsed');
            mainContent.classList.remove('sidebar-open', 'sidebar-collapsed');
            inputSection.classList.remove('sidebar-collapsed', 'sidebar-hidden');
            sidebarCollapsed = false;
        } else {
            // Switch to desktop layout
            sidebar.classList.remove('show');
            if (!sidebarCollapsed) {
                mainContent.classList.add('sidebar-open');
                mainContent.classList.remove('sidebar-collapsed');
                inputSection.classList.remove('sidebar-collapsed');
            }
        }
    }
});

async function logout() {
    if (confirm('Are you sure you want to logout?')) {
        try {
            await fetch('/logout_auth', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'}
            });
        } catch (error) {
            console.error('Logout error:', error);
        }
        
        // Redirect to login page
        window.location.href = '/';
    }
}

// Global search functionality
let searchResults = [];
let isSearchMode = false;

async function performGlobalSearch() {
    const searchInput = document.getElementById('globalSearchInput');
    if (!searchInput) {
        console.error('Global search input not found');
        return;
    }
    
    const query = searchInput.value.trim();
    
    if (query.length < 2) {
        if (query.length === 0) {
            clearGlobalSearch();
        }
        return;
    }
    
    try {
        const response = await fetch('/search', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({query: query})
        });
        
        const data = await response.json();
        
        if (response.ok) {
            searchResults = data.matches;
            displaySearchResults(data.matches, query);
            isSearchMode = true;
        } else {
            console.error('Search error:', data.error);
        }
    } catch (error) {
        console.error('Search error:', error);
    }
}

function displaySearchResults(matches, query) {
    const sessionList = document.getElementById('sessionList');
    sessionList.innerHTML = '';
    
    if (matches.length === 0) {
        sessionList.innerHTML = '<div class="no-results">No messages found</div>';
        return;
    }
    
    // Add search header
    const header = document.createElement('div');
    header.className = 'search-header';
    header.innerHTML = `
        <div class="search-results-title">${matches.length} message${matches.length > 1 ? 's' : ''} found</div>
        <button class="clear-search-btn" onclick="clearGlobalSearch()">
            <i class="fas fa-times"></i>
        </button>
    `;
    sessionList.appendChild(header);
    
    matches.forEach((match, index) => {
        const div = document.createElement('div');
        div.className = 'search-result-item';
        
        // Highlight matching text in message
        const highlightedMessage = highlightText(match.message.substring(0, 120), query);
        
        // Format timestamp
        const date = new Date(match.timestamp);
        const timeStr = date.toLocaleDateString() + ' ' + date.toLocaleTimeString([], {hour: '2-digit', minute:'2-digit'});
        
        div.innerHTML = `
            <div class="search-result-header" onclick="loadConversationWithMessage(${match.session_id}, ${match.message_id})">
                <div class="search-result-title">${match.session_name}</div>
                <div class="search-result-role">${match.role === 'user' ? 'You' : 'Agent'}</div>
            </div>
            <div class="search-result-preview">${highlightedMessage}...</div>
            <div class="search-result-time">${timeStr}</div>
        `;
        
        sessionList.appendChild(div);
    });
}

function highlightText(text, query) {
    const regex = new RegExp(`(${query})`, 'gi');
    return text.replace(regex, '<mark>$1</mark>');
}

function clearGlobalSearch() {
    const searchInput = document.getElementById('globalSearchInput');
    if (searchInput) {
        searchInput.value = '';
    }
    isSearchMode = false;
    searchResults = [];
    displaySessions(); // Show normal sessions
}

function toggleGlobalSearch() {
    const searchContainer = document.getElementById('globalSearchContainer');
    const searchInput = document.getElementById('globalSearchInput');
    
    if (!searchContainer || !searchInput) {
        console.error('Search elements not found');
        return;
    }
    
    if (searchContainer.style.display === 'none' || !searchContainer.style.display) {
        searchContainer.style.display = 'block';
        setTimeout(() => searchInput.focus(), 100);
    } else {
        searchContainer.style.display = 'none';
        clearGlobalSearch();
    }
}