// -------------------------------------
// Initialisation Bootstrap tooltips
// -------------------------------------
document.addEventListener('DOMContentLoaded', function () {
    const tooltipTriggerList = [].slice.call(
        document.querySelectorAll('[data-bs-toggle="tooltip"]')
    );
    tooltipTriggerList.map(function (tooltipTriggerEl) {
        return new bootstrap.Tooltip(tooltipTriggerEl);
    });
});

// -------------------------------------
// Envoi du message vers Django
// -------------------------------------
function sendMessage() {
    const input = document.getElementById('userInput');
    const message = input.value.trim();

    if (message === '') return;

    // Afficher message utilisateur
    addMessage(message, 'user');
    input.value = '';

    showTypingIndicator();

    fetch('/api/chat/', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
        },
        body: JSON.stringify({ message: message })
    })
    .then(response => response.json())
    .then(data => {
        removeTypingIndicator();

        if (data.bot_reply) {
            addMessage(data.bot_reply, 'bot');
        } else {
            addMessage("⚠️ Réponse invalide du serveur.", 'bot');
        }
    })
    .catch(error => {
        removeTypingIndicator();
        addMessage("❌ Erreur serveur. Veuillez réessayer.", 'bot');
        console.error(error);
    });
}

// -------------------------------------
// Ajout d'un message au chat
// -------------------------------------
function addMessage(text, sender) {
    const chatMessages = document.getElementById('chatMessages');
    const messageDiv = document.createElement('div');
    messageDiv.className = `message ${sender}-message`;

    const avatar = document.createElement('div');
    avatar.className = 'message-avatar';
    avatar.innerHTML = sender === 'bot'
        ? '<i class="bi bi-robot"></i>'
        : '<i class="bi bi-person-fill"></i>';

    const content = document.createElement('div');
    content.className = 'message-content';
    content.innerHTML = `<p>${text}</p>`;

    messageDiv.appendChild(avatar);
    messageDiv.appendChild(content);
    chatMessages.appendChild(messageDiv);

    chatMessages.scrollTop = chatMessages.scrollHeight;
}

// -------------------------------------
// Typing indicator
// -------------------------------------
function showTypingIndicator() {
    const chatMessages = document.getElementById('chatMessages');

    const typingDiv = document.createElement('div');
    typingDiv.className = 'message bot-message';
    typingDiv.id = 'typingIndicator';

    typingDiv.innerHTML = `
        <div class="message-avatar">
            <i class="bi bi-robot"></i>
        </div>
        <div class="message-content">
            <div class="typing-indicator">
                <span></span>
                <span></span>
                <span></span>
            </div>
        </div>
    `;

    chatMessages.appendChild(typingDiv);
    chatMessages.scrollTop = chatMessages.scrollHeight;
}

function removeTypingIndicator() {
    const indicator = document.getElementById('typingIndicator');
    if (indicator) indicator.remove();
}

// -------------------------------------
// Gestion touche Entrée
// -------------------------------------
function handleKeyPress(event) {
    if (event.key === 'Enter') {
        event.preventDefault();
        sendMessage();
    }
}

// -------------------------------------
// Suggestions rapides
// -------------------------------------
function setSuggestion(text) {
    const input = document.getElementById('userInput');
    input.value = text;
    input.focus();
}

// -------------------------------------
// Boutons sidebar
// -------------------------------------
function selectAction(action) {
    let message = '';

    switch (action) {
        case 'market':
            message = 'Résumé du marché crypto';
            break;
        case 'btc':
            message = 'Analyse du Bitcoin';
            break;
        case 'eth':
            message = 'Analyse de Ethereum';
            break;
        case 'prediction':
            message = 'Fais une prédiction crypto';
            break;
    }

    document.getElementById('userInput').value = message;
    sendMessage();
}
