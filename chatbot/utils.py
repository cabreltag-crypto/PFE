# chatbot/utils.py

from django.conf import settings
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.messages import HumanMessage, SystemMessage

from .models import Conversation


# -----------------------------------------------------------------------------
# Section 1 - Titres de conversation
# -----------------------------------------------------------------------------

def generate_conversation_title(message: str) -> str:
    prompt = (
        "Genere un titre court (4 a 7 mots) a partir du message utilisateur. "
        "Retire les stop-words et garde les mots cles. "
        "Pas de ponctuation finale, pas de date. "
        "Reponds uniquement avec le titre. "
        f"Message: {message}"
    )
    try:
        api_key = getattr(settings, "GOOGLE_API_KEY", "")
        model = getattr(settings, "GEMINI_MODEL", "gemini-2.5-flash")
        llm = ChatGoogleGenerativeAI(model=model, api_key=api_key)
        response = llm.invoke([
            SystemMessage(content="Tu es un generateur de titres courts."),
            HumanMessage(content=prompt),
        ])
        title = _normalize_llm_content(response.content).strip()
        words = title.split()
        if len(words) > 7:
            title = " ".join(words[:7]).strip()
        return title
    except Exception:
        return _fallback_title(message)


def _normalize_llm_content(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for item in content:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict):
                text = item.get("text") or item.get("content")
                if text:
                    parts.append(text)
            else:
                parts.append(str(item))
        return "\n".join(p for p in parts if p)
    if isinstance(content, dict):
        return content.get("text") or content.get("content") or str(content)
    return str(content)


def _fallback_title(message: str) -> str:
    if not message:
        return "Nouvelle conversation"
    text = message.strip().lower()
    for ch in ",.;:!?()[]{}<>\"'":
        text = text.replace(ch, " ")
    words = [w for w in text.split() if w]
    stop = {
        "le", "la", "les", "un", "une", "des", "de", "du", "au", "aux",
        "et", "ou", "mais", "donc", "or", "ni", "car",
        "je", "tu", "il", "elle", "nous", "vous", "ils", "elles",
        "mon", "ton", "son", "ma", "ta", "sa", "mes", "tes", "ses",
        "pour", "par", "sur", "dans", "avec", "sans", "en", "a", "d",
        "est", "sont", "etre", "avoir", "ce", "ces", "cette", "cet",
        "que", "qui", "quoi", "ou", "ou", "ne", "pas", "fais", "donne", "dis",
    }
    keywords = [w for w in words if w not in stop] or words
    title = " ".join(keywords[:7]).strip()
    return title[:120] if title else "Nouvelle conversation"


# -----------------------------------------------------------------------------
# Section 2 - Gestion des conversations (extrait de views.py)
# -----------------------------------------------------------------------------

def get_or_create_conversation(request, conversation_id=None):
    """
    Recupere ou cree une conversation selon que l'utilisateur
    est authentifie ou anonyme. Met a jour la session.
    """
    if request.user.is_authenticated:
        conversation = None

        if conversation_id:
            # Tenter de rattacher une conv anonyme existante
            anon = Conversation.objects.filter(
                id=conversation_id, user__isnull=True
            ).first()
            if anon:
                anon.user = request.user
                anon.save()
                conversation = anon
            else:
                conversation = Conversation.objects.filter(
                    id=conversation_id, user=request.user
                ).first()

        if not conversation:
            conversation = (
                Conversation.objects.filter(user=request.user)
                .order_by("-created_at")
                .first()
            )

        if not conversation:
            conversation = Conversation.objects.create(user=request.user)

    else:
        conversation = None
        if conversation_id:
            conversation = Conversation.objects.filter(id=conversation_id).first()
        if not conversation:
            conversation = Conversation.objects.create()

    request.session["conversation_id"] = conversation.id
    return conversation


def build_ollama_messages(conversation, user_message: str, max_context: int = 6):
    """
    Construit la liste de messages a envoyer a Ollama
    (contexte recent + message systeme).
    """
    recent = list(
        conversation.messages.order_by("-created_at")[:max_context]
    )
    recent.reverse()

    messages = [
        {
            "role": "assistant" if msg.sender == "bot" else "user",
            "content": msg.text,
        }
        for msg in recent
    ]

    system = {
        "role": "system",
        "content": (
            "Tu es un assistant specialise en analyse financiere et crypto-monnaies. "
            "Reponds uniquement aux questions sur la finance et les cryptos. "
            "Reponds toujours en francais. "
            "Si la question sort du contexte, dis-le clairement."
        ),
    }
    return [system] + messages
