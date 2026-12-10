from django.urls import path
from . import views

app_name = 'chat'

urlpatterns = [
    path('', views.inbox, name='inbox'),
    path('unread-count/', views.unread_count, name='unread_count'),
    path('read/<str:username>/', views.mark_read, name='mark_read'),
    path('<str:username>/', views.chat_view, name='chat_view'),
]
