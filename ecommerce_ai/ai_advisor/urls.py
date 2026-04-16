from django.urls import path
from . import views

app_name = 'ai_advisor'
urlpatterns = [
    path('chat/', views.ChatAdvisorView.as_view(), name='chat'),
    path('track/', views.TrackBehaviorView.as_view(), name='track'),
    path('profile/', views.CustomerProfileView.as_view(), name='profile'),
]
