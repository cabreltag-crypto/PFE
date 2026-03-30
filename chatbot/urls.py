from django.urls import path
from .views import (
    chat_api,
    chatbot,
    signup,
    new_conversation,
    rename_conversation,
    delete_conversation,
    prediction_crypto,
    prediction_redirect,
)


urlpatterns = [
    path('', chatbot, name='chatbot'),
    path('api/chat/', chat_api, name='chat_api'),
    path('conversations/new/', new_conversation, name='new_conversation'),
    path('conversations/rename/', rename_conversation, name='rename_conversation'),
    path('conversations/delete/', delete_conversation, name='delete_conversation'),
    path('prediction', prediction_redirect, name='prediction_redirect'),
    path('prediction/', prediction_crypto, name='prediction_crypto'),
    path('accounts/signup/', signup, name='signup'),
]
