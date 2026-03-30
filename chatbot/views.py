# chatbot/views.py

import json
import logging
from django.conf import settings
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import render, redirect
from django.views.decorators.csrf import csrf_exempt

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_google_genai import ChatGoogleGenerativeAI

from .forms import ChatInputForm, SignUpForm
from .models import Conversation, Message
from .prediction.lstm_predictor import load_metadata, run_lstm_prediction
from .utils import (
    generate_conversation_title,
    get_or_create_conversation,
)


# ─────────────────────────────────────────────
#  Chatbot principal
# ─────────────────────────────────────────────

@login_required(login_url='login')
def chatbot(request):
    conv_id      = request.GET.get('c') or request.session.get('conversation_id')
    conversation = get_or_create_conversation(request, conv_id)

    conversations = []
    if request.user.is_authenticated:
        conversations = Conversation.objects.filter(
            user=request.user
        ).order_by('-created_at')

    return render(request, 'chatbot/index.html', {
        'form'                  : ChatInputForm(),
        'chat_history'          : conversation.messages.order_by('created_at'),
        'conversations'         : conversations,
        'active_conversation_id': conversation.id,
    })


# ─────────────────────────────────────────────
#  Prédiction crypto
# ─────────────────────────────────────────────

@login_required(login_url='login')
def prediction_crypto(request):
    symbol       = request.GET.get("symbol", "BTC").upper()
    currency     = request.GET.get("currency", "USD").upper()
    history_days = max(30,  min(int(request.GET.get("history_days", 730)), 2000))
    target_date  = request.GET.get("target_date", "")

    data  = None
    error = None
    assets = []

    try:
        metadata = load_metadata()
        assets = sorted(metadata.get("cryptos_list", []))
    except Exception as exc:
        logging.warning("Impossible de charger la liste des cryptos du modele", exc_info=exc)

    if assets and symbol not in assets:
        symbol = assets[0]

    if symbol:
        try:
            data = run_lstm_prediction(
                symbol       = symbol,
                currency     = currency,
                api_key      = getattr(settings, "CRYPTOCOMPARE_API_KEY", ""),
                history_days = history_days,
                target_date  = target_date or None,
            )
        except FileNotFoundError as exc:
            logging.error("Modèle LSTM introuvable", exc_info=exc)
            error = "Le modèle LSTM n'est pas encore entraîné. Lance le notebook Couche 3."
        except Exception as exc:
            logging.exception("Erreur prédiction crypto", exc_info=exc)
            error = "Impossible de calculer la prédiction pour le moment."

    if data:
        data["hist_dates_json"] = json.dumps(data.get("historical_dates", []))
        data["hist_prices_json"] = json.dumps(data.get("historical_prices", []))
        pred_dates = [p["date"] for p in data.get("predictions", [])]
        pred_prices = [p["prix"] for p in data.get("predictions", [])]
        data["pred_dates_json"] = json.dumps(pred_dates)
        data["pred_prices_json"] = json.dumps(pred_prices)

    return render(request, "chatbot/prediction_crypto.html", {
        "symbol"      : symbol,
        "currency"    : "USD",
        "history_days": history_days,
        "target_date" : target_date,
        "assets"      : assets,
        "data"        : data,
        "error"       : error,
    })


def prediction_redirect(request):
    return redirect("prediction_crypto")


# ─────────────────────────────────────────────
#  API Chat
# ─────────────────────────────────────────────

@csrf_exempt
def chat_api(request):
    if request.method != "POST":
        return JsonResponse({'error': 'Requête invalide'}, status=400)

    form = ChatInputForm(request.POST)
    if not form.is_valid():
        return JsonResponse({'error': 'Requête invalide'}, status=400)

    user_message  = form.cleaned_data['message']
    conv_id       = request.POST.get('conversation_id') or request.session.get('conversation_id')
    conversation  = get_or_create_conversation(request, conv_id)

    logging.debug(f"[chat_api] message_len={len(user_message)} conv_id={conv_id}")

    # Sauvegarde du message utilisateur
    Message.objects.create(conversation=conversation, sender='user', text=user_message)

    # Génération du titre si absent
    if not conversation.title and not conversation.title_is_user_set:
        conversation.title = generate_conversation_title(user_message)
        conversation.save(update_fields=['title'])

    # Appel Gemini
    try:
        system_prompt = (
            "Tu es un assistant specialise en analyse financiere et crypto-monnaies. "
            "Reponds uniquement aux questions sur la finance et les cryptos. "
            "Reponds toujours en francais. "
            "Si la question sort du contexte, dis-le clairement."
        )

        history = list(conversation.messages.order_by("-created_at")[:6])
        history.reverse()

        lc_messages = [SystemMessage(content=system_prompt)]
        for msg in history:
            if msg.sender == "bot":
                lc_messages.append(AIMessage(content=msg.text))
            else:
                lc_messages.append(HumanMessage(content=msg.text))

        preferred = (getattr(settings, "GEMINI_MODEL", "") or "").strip()
        candidates = [preferred] if preferred else []
        for name in [
            "gemini-2.5-flash",
            "gemini-2.5-flash-lite",
            "gemini-1.5-flash",
            "gemini-1.5-pro",
        ]:
            if name not in candidates:
                candidates.append(name)

        response = None
        last_exc = None
        used_model = None
        for model_name in candidates:
            try:
                llm = ChatGoogleGenerativeAI(
                    model=model_name,
                    api_key=getattr(settings, "GOOGLE_API_KEY", ""),
                    temperature=0.3,
                )
                response = llm.invoke(lc_messages)
                used_model = model_name
                break
            except Exception as exc:
                last_exc = exc
                logging.warning("Modele Gemini indisponible: %s", model_name, exc_info=exc)

        if response is None:
            raise last_exc

        logging.info("Gemini OK (modele=%s)", used_model)
        bot_reply = response.content if hasattr(response, "content") else str(response)
    except Exception as exc:
        logging.exception("Erreur Gemini", exc_info=exc)
        bot_reply = (
            "Gemini est indisponible. "
            "Verifiez la cle API et le modele configure dans settings.py."
        )
    logging.debug(f"[chat_api] reply_len={len(bot_reply)}")

    Message.objects.create(conversation=conversation, sender='bot', text=bot_reply)
    return JsonResponse({'bot_reply': bot_reply})


# ─────────────────────────────────────────────
#  Gestion des conversations
# ─────────────────────────────────────────────

@login_required(login_url='login')
def new_conversation(request):
    if request.method == 'POST':
        conversation = Conversation.objects.create(user=request.user)
        request.session['conversation_id'] = conversation.id
        return redirect('chatbot')
    return redirect('chatbot')


@login_required(login_url='login')
def rename_conversation(request):
    if request.method != 'POST':
        return JsonResponse({'error': 'Méthode non autorisée'}, status=405)

    conv_id = request.POST.get('conversation_id')
    title   = request.POST.get('title', '')

    if not conv_id:
        return JsonResponse({'error': 'conversation_id requis'}, status=400)

    conversation = Conversation.objects.filter(
        id=conv_id, user=request.user
    ).first()
    if not conversation:
        return JsonResponse({'error': 'Conversation introuvable'}, status=404)

    conversation.title             = title
    conversation.title_is_user_set = True
    conversation.save(update_fields=['title', 'title_is_user_set'])
    return JsonResponse({'ok': True, 'title': title})


@login_required(login_url='login')
def delete_conversation(request):
    if request.method != 'POST':
        return JsonResponse({'error': 'Méthode non autorisée'}, status=405)

    conv_id = request.POST.get('conversation_id')
    if not conv_id:
        return JsonResponse({'error': 'conversation_id requis'}, status=400)

    conversation = Conversation.objects.filter(
        id=conv_id, user=request.user
    ).first()
    if not conversation:
        return JsonResponse({'error': 'Conversation introuvable'}, status=404)

    conversation.delete()
    if request.session.get('conversation_id') == str(conv_id):
        request.session.pop('conversation_id', None)

    return JsonResponse({'ok': True})


# ─────────────────────────────────────────────
#  Inscription
# ─────────────────────────────────────────────

def signup(request):
    if request.method == 'POST':
        form = SignUpForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            # Rattacher la conversation anonyme éventuelle
            conv_id = request.session.get('conversation_id')
            if conv_id:
                anon = Conversation.objects.filter(
                    id=conv_id, user__isnull=True
                ).first()
                if anon:
                    anon.user = user
                    anon.save()
            return redirect('chatbot')
    else:
        form = SignUpForm()

    return render(request, 'registration/signup.html', {'form': form})


