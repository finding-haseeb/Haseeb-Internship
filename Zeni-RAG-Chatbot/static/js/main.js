// App State Management
const state = {
    currentMode: 'chat', // 'chat' or 'rag'
    selectedModel: '',
    documents: [],
    messages: [], // Conversation history: { role: 'user'|'assistant', content: '...' }
    isGenerating: false,
    isOllamaOnline: false,
    abortController: null
};

// DOM Elements
const sidebar = document.getElementById('sidebar');
const menuToggle = document.getElementById('menuToggle');
const themeToggle = document.getElementById('themeToggle');
const modelSelect = document.getElementById('modelSelect');
const modeChat = document.getElementById('modeChat');
const modeRag = document.getElementById('modeRag');
const ragSection = document.getElementById('ragSection');
const uploadZone = document.getElementById('uploadZone');
const fileInput = document.getElementById('fileInput');
const uploadProgressContainer = document.getElementById('uploadProgressContainer');
const uploadFileName = document.getElementById('uploadFileName');
const uploadFileStatus = document.getElementById('uploadFileStatus');
const uploadProgressBarFill = document.getElementById('uploadProgressBarFill');
const documentsList = document.getElementById('documentsList');
const docCount = document.getElementById('docCount');
const statusIndicator = document.getElementById('statusIndicator');
const statusText = document.getElementById('statusText');
const headerTitle = document.getElementById('headerTitle');
const headerSubtitle = document.getElementById('headerSubtitle');
const clearChatBtn = document.getElementById('clearChatBtn');
const messageFeed = document.getElementById('messageFeed');
const welcomeContainer = document.getElementById('welcomeContainer');
const chatInput = document.getElementById('chatInput');
const sendBtn = document.getElementById('sendBtn');
const stopBtn = document.getElementById('stopBtn');
const ragFileSelectorContainer = document.getElementById('ragFileSelectorContainer');
const ragFileSelect = document.getElementById('ragFileSelect');

// Initialize App
document.addEventListener('DOMContentLoaded', () => {
    initTheme();
    checkOllamaStatus();
    fetchDocuments();
    setupEventListeners();
});

// Setup Theme
function initTheme() {
    const savedTheme = localStorage.getItem('theme') || 'dark';
    if (savedTheme === 'light') {
        document.body.classList.remove('dark-theme');
        document.body.classList.add('light-theme');
    } else {
        document.body.classList.remove('light-theme');
        document.body.classList.add('dark-theme');
    }
}

// Check Ollama Server Connection
async function checkOllamaStatus() {
    statusIndicator.className = 'status-indicator offline';
    statusText.innerText = 'Checking Ollama...';
    
    try {
        const response = await fetch('/api/models');
        const data = await response.json();
        
        if (data.error) {
            state.isOllamaOnline = false;
            statusIndicator.className = 'status-indicator offline';
            statusText.innerText = 'Ollama Offline';
            showToast('Ollama offline. Make sure to run "ollama serve"', 'error');
            populateModels([]);
        } else {
            state.isOllamaOnline = true;
            statusIndicator.className = 'status-indicator online';
            statusText.innerText = 'Ollama Online';
            populateModels(data.models);
        }
    } catch (e) {
        state.isOllamaOnline = false;
        statusIndicator.className = 'status-indicator offline';
        statusText.innerText = 'Connection Refused';
        populateModels([]);
    }
}

// Populate Models Dropdown
function populateModels(models) {
    modelSelect.innerHTML = '';
    
    if (!models || models.length === 0) {
        const opt = document.createElement('option');
        opt.value = '';
        opt.innerText = 'No models available';
        opt.disabled = true;
        opt.selected = true;
        modelSelect.appendChild(opt);
        sendBtn.disabled = true;
        return;
    }
    
    models.forEach((model, index) => {
        const opt = document.createElement('option');
        opt.value = model.name;
        opt.innerText = model.name;
        if (index === 0) {
            opt.selected = true;
            state.selectedModel = model.name;
        }
        modelSelect.appendChild(opt);
    });
    
    state.selectedModel = modelSelect.value;
    updateSendButtonState();
}

// Fetch Indexed Documents
async function fetchDocuments() {
    try {
        const response = await fetch('/api/documents');
        const data = await response.json();
        state.documents = data.documents || [];
        renderDocumentsList();
    } catch (e) {
        console.error('Error fetching documents:', e);
        showToast('Failed to fetch documents list.', 'error');
    }
}

// Render Documents List
function renderDocumentsList() {
    docCount.innerText = state.documents.length;
    documentsList.innerHTML = '';
    
    if (state.documents.length === 0) {
        documentsList.innerHTML = `
            <div class="empty-docs-message">
                No documents uploaded yet. Upload PDFs or text files to start.
            </div>
        `;
        populateFileSelectDropdown();
        return;
    }
    
    state.documents.forEach(doc => {
        const item = document.createElement('div');
        item.className = 'doc-item';
        item.innerHTML = `
            <div class="doc-details">
                <div class="doc-title" title="${doc.doc_name}">${doc.doc_name}</div>
                <div class="doc-meta">${doc.chunk_count} chunks</div>
            </div>
            <button class="doc-delete-btn" data-id="${doc.doc_id}" title="Delete document">
                <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="3 6 5 6 21 6"></polyline><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"></path><line x1="10" y1="11" x2="10" y2="17"></line><line x1="14" y1="11" x2="14" y2="17"></line></svg>
            </button>
        `;
        
        // Delete button listener
        item.querySelector('.doc-delete-btn').addEventListener('click', async (e) => {
            const btn = e.currentTarget;
            const docId = btn.getAttribute('data-id');
            await deleteDocument(docId);
        });
        
        documentsList.appendChild(item);
    });
    
    populateFileSelectDropdown();
}

// Delete Document
async function deleteDocument(docId) {
    try {
        const response = await fetch(`/api/documents/${docId}`, {
            method: 'DELETE'
        });
        const data = await response.json();
        
        if (data.status === 'success') {
            showToast('Document removed successfully.', 'success');
            await fetchDocuments();
        } else {
            showToast('Failed to delete document.', 'error');
        }
    } catch (e) {
        console.error('Error deleting document:', e);
        showToast('Error deleting document.', 'error');
    }
}

// Upload File
function uploadFile(file) {
    if (!file) return;
    
    // Create Form Data
    const formData = new FormData();
    formData.append('file', file);
    formData.append('chunk_size', 800);
    formData.append('chunk_overlap', 150);
    
    // Show progress bar
    uploadProgressContainer.classList.remove('hidden');
    uploadFileName.innerText = file.name;
    uploadFileStatus.innerText = '0%';
    uploadProgressBarFill.style.width = '0%';
    
    const xhr = new XMLHttpRequest();
    xhr.open('POST', '/api/documents/upload', true);
    
    xhr.upload.onprogress = (e) => {
        if (e.lengthComputable) {
            const percent = Math.round((e.loaded / e.total) * 100);
            uploadFileStatus.innerText = percent + '%';
            uploadProgressBarFill.style.width = percent + '%';
        }
    };
    
    xhr.onload = async () => {
        uploadProgressContainer.classList.add('hidden');
        if (xhr.status === 200) {
            const response = JSON.parse(xhr.responseText);
            showToast(`Uploaded successfully! Indexed ${response.chunks_count} chunks.`, 'success');
            await fetchDocuments();
        } else {
            let errorText = 'Upload failed.';
            try {
                const res = JSON.parse(xhr.responseText);
                errorText = res.detail || errorText;
            } catch (_) {}
            showToast(errorText, 'error');
        }
    };
    
    xhr.onerror = () => {
        uploadProgressContainer.classList.add('hidden');
        showToast('Network error during file upload.', 'error');
    };
    
    xhr.send(formData);
}

// Setup Event Listeners
function setupEventListeners() {
    // Responsive Mobile Menu
    menuToggle.addEventListener('click', () => {
        sidebar.classList.toggle('open');
    });
    
    // Close sidebar clicking outside on mobile
    document.addEventListener('click', (e) => {
        if (window.innerWidth <= 768) {
            if (!sidebar.contains(e.target) && !menuToggle.contains(e.target) && sidebar.classList.contains('open')) {
                sidebar.classList.remove('open');
            }
        }
    });

    // Theme Toggle
    themeToggle.addEventListener('click', () => {
        if (document.body.classList.contains('dark-theme')) {
            document.body.classList.remove('dark-theme');
            document.body.classList.add('light-theme');
            localStorage.setItem('theme', 'light');
            showToast('Light mode active', 'info');
        } else {
            document.body.classList.remove('light-theme');
            document.body.classList.add('dark-theme');
            localStorage.setItem('theme', 'dark');
            showToast('Dark mode active', 'info');
        }
    });

    // Model Change
    modelSelect.addEventListener('change', () => {
        state.selectedModel = modelSelect.value;
        showToast(`Switched model to ${state.selectedModel}`, 'info');
    });

    // Chat Mode Switch
    modeChat.addEventListener('click', () => switchMode('chat'));
    modeRag.addEventListener('click', () => switchMode('rag'));

    // Drag and Drop Upload Event Listeners
    uploadZone.addEventListener('click', () => fileInput.click());
    fileInput.addEventListener('change', (e) => {
        if (e.target.files.length > 0) {
            uploadFile(e.target.files[0]);
        }
    });

    ['dragenter', 'dragover'].forEach(eventName => {
        uploadZone.addEventListener(eventName, (e) => {
            e.preventDefault();
            uploadZone.classList.add('dragover');
        }, false);
    });

    ['dragleave', 'drop'].forEach(eventName => {
        uploadZone.addEventListener(eventName, (e) => {
            e.preventDefault();
            uploadZone.classList.remove('dragover');
        }, false);
    });

    uploadZone.addEventListener('drop', (e) => {
        const dt = e.dataTransfer;
        const files = dt.files;
        if (files.length > 0) {
            uploadFile(files[0]);
        }
    }, false);

    // Textarea Auto-Resize
    chatInput.addEventListener('input', () => {
        chatInput.style.height = 'auto';
        chatInput.style.height = (chatInput.scrollHeight) + 'px';
        updateSendButtonState();
    });

    // Keyboard Send
    chatInput.addEventListener('keydown', (e) => {
        if (e.key === 'Enter' && !e.shiftKey) {
            e.preventDefault();
            sendMessage();
        }
    });

    // Button Send
    sendBtn.addEventListener('click', sendMessage);
    
    // Button Stop
    stopBtn.addEventListener('click', () => {
        if (state.abortController) {
            state.abortController.abort();
        }
    });

    // Clear Conversation
    clearChatBtn.addEventListener('click', () => {
        if (state.messages.length === 0) return;
        if (confirm('Clear the conversation?')) {
            state.messages = [];
            messageFeed.innerHTML = '';
            welcomeContainer.style.display = 'flex';
            messageFeed.appendChild(welcomeContainer);
            updateSendButtonState();
            showToast('Chat history cleared.', 'info');
        }
    });
}

// Switch Application Mode (Direct vs RAG)
function switchMode(mode) {
    if (state.currentMode === mode) return;
    
    state.currentMode = mode;
    
    if (mode === 'chat') {
        modeChat.classList.add('active');
        modeRag.classList.remove('active');
        ragSection.classList.add('hidden');
        ragFileSelectorContainer.classList.add('hidden');
        headerTitle.innerText = 'Direct Chat Mode';
        headerSubtitle.innerText = 'Conversing with LLM directly';
        showToast('Switched to Direct Chat mode', 'info');
    } else {
        modeRag.classList.add('active');
        modeChat.classList.remove('active');
        ragSection.classList.remove('hidden');
        ragFileSelectorContainer.classList.remove('hidden');
        headerTitle.innerText = 'RAG Mode';
        headerSubtitle.innerText = 'Ask questions based on your documents';
        showToast('Switched to RAG Knowledge Base mode', 'info');
    }
}

// Manage Send Button Enabled State
function updateSendButtonState() {
    const textValid = chatInput.value.trim().length > 0;
    const modelValid = state.selectedModel !== '';
    const canSend = textValid && modelValid && state.isOllamaOnline && !state.isGenerating;
    
    if (state.isGenerating) {
        sendBtn.classList.add('hidden');
        stopBtn.classList.remove('hidden');
    } else {
        stopBtn.classList.add('hidden');
        sendBtn.classList.remove('hidden');
        sendBtn.disabled = !canSend;
    }
}

// Send Message Flow
async function sendMessage() {
    const text = chatInput.value.trim();
    if (!text || state.isGenerating || !state.selectedModel) return;
    
    // Clear textarea
    chatInput.value = '';
    chatInput.style.height = 'auto';
    
    // Hide Welcome text
    if (welcomeContainer.parentNode) {
        welcomeContainer.remove();
    }
    
    // Append User Message to DOM
    appendMessage('user', text);
    state.messages.push({ role: 'user', content: text });
    
    // Create Assistant Placeholder message in DOM
    const assistantBubble = appendPlaceholderMessage();
    
    state.isGenerating = true;
    updateSendButtonState();
    
    // Setup AbortController for cancel capability
    state.abortController = new AbortController();
    const { signal } = state.abortController;
    
    // Scroll to bottom
    scrollToBottom();
    
    let rawAccumulatedText = '';
    try {
        const endpoint = state.currentMode === 'chat' ? '/api/chat' : '/api/chat/rag';
        
        // Build payload
        const payload = {
            model: state.selectedModel,
            messages: state.messages
        };
        
        // Add doc_id if filtering by a specific file in RAG mode
        if (state.currentMode === 'rag') {
            const selectedDoc = ragFileSelect.value;
            if (selectedDoc) {
                payload.doc_id = selectedDoc;
            }
        }
        
        const response = await fetch(endpoint, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify(payload),
            signal: signal
        });
        
        if (!response.ok) {
            throw new Error(`Server returned HTTP ${response.status}`);
        }
        
        const reader = response.body.getReader();
        const decoder = new TextDecoder('utf-8');
        let buffer = '';
        
        // Remove typing indicator from bubble before rendering text
        assistantBubble.innerHTML = '';
        
        // Keep track of text node container inside the assistant bubble
        const textContainer = document.createElement('div');
        textContainer.className = 'markdown-body';
        assistantBubble.appendChild(textContainer);
        
        while (true) {
            const { value, done } = await reader.read();
            if (done) break;
            
            buffer += decoder.decode(value, { stream: true });
            const lines = buffer.split('\n');
            buffer = lines.pop(); // Keep last incomplete line in buffer
            
            for (const line of lines) {
                const trimmed = line.trim();
                if (trimmed.startsWith('data: ')) {
                    try {
                        const jsonStr = trimmed.substring(6);
                        const data = JSON.parse(jsonStr);
                        
                        if (data.error) {
                            textContainer.innerHTML = `<span style="color:var(--danger)">Error: ${data.error}</span>`;
                            break;
                        }
                        
                        // Render RAG sources (if present as the first SSE pack)
                        if (data.sources && data.sources.length > 0) {
                            renderSources(assistantBubble, data.sources);
                        }
                        
                        // Stream character content
                        if (data.content) {
                            rawAccumulatedText += data.content;
                            textContainer.innerHTML = markdownToHtml(rawAccumulatedText);
                            scrollToBottom();
                        }
                        
                    } catch (err) {
                        console.error('Error parsing SSE json:', err, trimmed);
                    }
                }
            }
        }
        
        // Push final generated text to state messages
        state.messages.push({ role: 'assistant', content: rawAccumulatedText });
        
    } catch (error) {
        if (rawAccumulatedText) {
            state.messages.push({ role: 'assistant', content: rawAccumulatedText });
        }
        if (error.name === 'AbortError') {
            console.log('Stream generation aborted by user.');
            const note = document.createElement('div');
            note.style.fontSize = '0.75rem';
            note.style.color = 'var(--text-muted)';
            note.style.marginTop = '8px';
            note.style.fontStyle = 'italic';
            note.innerText = '(Generation stopped by user)';
            const textContainer = assistantBubble.querySelector('.markdown-body');
            if (textContainer) {
                textContainer.appendChild(note);
            } else {
                assistantBubble.appendChild(note);
            }
        } else {
            console.error('Error during chat stream:', error);
            showToast(error.message, 'error');
            
            // Render error on screen
            const lastBubble = messageFeed.querySelector('.assistant-row:last-child .message-bubble');
            if (lastBubble) {
                lastBubble.innerHTML = `<span style="color:var(--danger)">Connection failed. Is the backend running? (${error.message})</span>`;
            }
        }
    } finally {
        state.isGenerating = false;
        state.abortController = null;
        updateSendButtonState();
        scrollToBottom();
    }
}

// Append User or static Assistant Message to feed
function appendMessage(role, text) {
    const row = document.createElement('div');
    row.className = `message-row ${role}-row`;
    
    const bubble = document.createElement('div');
    bubble.className = 'message-bubble';
    
    if (role === 'user') {
        bubble.innerText = text;
    } else {
        bubble.innerHTML = markdownToHtml(text);
    }
    
    row.appendChild(bubble);
    messageFeed.appendChild(row);
    scrollToBottom();
}

// Append Assistant typing placeholder
function appendPlaceholderMessage() {
    const row = document.createElement('div');
    row.className = 'message-row assistant-row';
    
    const bubble = document.createElement('div');
    bubble.className = 'message-bubble';
    
    // Add typing indicator dots
    bubble.innerHTML = `
        <div class="typing-indicator">
            <span></span>
            <span></span>
            <span></span>
        </div>
    `;
    
    row.appendChild(bubble);
    messageFeed.appendChild(row);
    return bubble;
}

// Render reference source context blocks in chat response
function renderSources(bubble, sources) {
    const sourcesContainer = document.createElement('div');
    sourcesContainer.className = 'rag-sources';
    
    // Toggle Button
    const toggleBtn = document.createElement('button');
    toggleBtn.className = 'sources-toggle';
    toggleBtn.innerHTML = `
        <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><polyline points="9 18 15 12 9 6"></polyline></svg>
        View Sources (${sources.length} matches)
    `;
    
    // Sources List
    const sourcesList = document.createElement('div');
    sourcesList.className = 'sources-list hidden';
    
    sources.forEach((src, idx) => {
        const card = document.createElement('div');
        card.className = 'source-card';
        
        // Round score to percentage
        const similarity = Math.round(src.score * 100);
        
        card.innerHTML = `
            <div class="source-card-header">
                <span class="source-title" title="${src.doc_name}">[${idx + 1}] ${src.doc_name}</span>
                <span class="source-score">${similarity}% match</span>
            </div>
            <div class="source-snippet">${src.text}</div>
        `;
        sourcesList.appendChild(card);
    });
    
    toggleBtn.addEventListener('click', () => {
        const isCollapsed = sourcesList.classList.contains('hidden');
        if (isCollapsed) {
            sourcesList.classList.remove('hidden');
            toggleBtn.classList.add('active');
            scrollToBottom();
        } else {
            sourcesList.classList.add('hidden');
            toggleBtn.classList.remove('active');
        }
    });
    
    sourcesContainer.appendChild(toggleBtn);
    sourcesContainer.appendChild(sourcesList);
    
    // Insert sources at the top of the bubble or below content? Below content is standard.
    // So we append it. It will sit nicely at the bottom of the assistant bubble.
    bubble.appendChild(sourcesContainer);
}

// Convert markdown text to HTML
function markdownToHtml(text) {
    if (!text) return '';
    
    // Escape HTML tag markers to prevent execution injection
    let html = text
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;');
        
    // 1. Multi-line code blocks
    html = html.replace(/```([a-zA-Z0-9+#-]+)?\n([\s\S]*?)```/g, (match, lang, code) => {
        const languageClass = lang ? ` class="language-${lang}"` : '';
        return `<pre><code${languageClass}>${code.trim()}</code></pre>`;
    });
    
    // 2. Inline code
    html = html.replace(/`([^`\n]+)`/g, '<code>$1</code>');
    
    // 3. Bold text
    html = html.replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>');
    html = html.replace(/__([^_]+)__/g, '<strong>$1</strong>');
    
    // 4. Bullet lists
    const lines = html.split('\n');
    let inList = false;
    const formattedLines = [];
    
    for (let line of lines) {
        const trimmed = line.trim();
        if (trimmed.startsWith('* ') || trimmed.startsWith('- ')) {
            if (!inList) {
                formattedLines.push('<ul>');
                inList = true;
            }
            // Remove marker and add list item
            formattedLines.push(`<li>${trimmed.substring(2)}</li>`);
        } else {
            if (inList) {
                formattedLines.push('</ul>');
                inList = false;
            }
            formattedLines.push(line);
        }
    }
    if (inList) {
        formattedLines.push('</ul>');
    }
    
    html = formattedLines.join('\n');
    
    // 5. Structure blocks using paragraphs and line-breaks
    const blocks = html.split('\n\n');
    const processedBlocks = blocks.map(block => {
        const trimmed = block.strip ? block.strip() : block.trim();
        if (!trimmed) return '';
        // Skip enclosing tags for already formatted lists or code blocks
        if (trimmed.startsWith('<pre>') || trimmed.startsWith('<ul>') || trimmed.startsWith('<li>') || trimmed.startsWith('</pre>') || trimmed.startsWith('</ul>')) {
            return trimmed;
        }
        return `<p>${trimmed.replace(/\n/g, '<br>')}</p>`;
    });
    
    return processedBlocks.join('');
}

// Scroll feed to bottom
function scrollToBottom() {
    messageFeed.scrollTop = messageFeed.scrollHeight;
}

// Toast System helper
function showToast(message, type = 'info') {
    const container = document.getElementById('toastContainer');
    const toast = document.createElement('div');
    toast.className = `toast ${type}`;
    
    let icon = 'ℹ️';
    if (type === 'success') icon = '✅';
    if (type === 'error') icon = '❌';
    if (type === 'warning') icon = '⚠️';
    
    toast.innerHTML = `<span>${icon}</span><span>${message}</span>`;
    container.appendChild(toast);
    
    setTimeout(() => {
        toast.style.opacity = '0';
        toast.style.transform = 'translateY(10px) scale(0.9)';
        setTimeout(() => toast.remove(), 300);
    }, 4000);
}

// Populate RAG file selector target dropdown
function populateFileSelectDropdown() {
    if (!ragFileSelect) return;
    
    const currentSelection = ragFileSelect.value;
    ragFileSelect.innerHTML = '<option value="">All Uploaded Files</option>';
    
    state.documents.forEach(doc => {
        const opt = document.createElement('option');
        opt.value = doc.doc_id;
        opt.innerText = doc.doc_name;
        ragFileSelect.appendChild(opt);
    });
    
    if (state.documents.some(d => d.doc_id === currentSelection)) {
        ragFileSelect.value = currentSelection;
    } else {
        ragFileSelect.value = '';
    }
}
