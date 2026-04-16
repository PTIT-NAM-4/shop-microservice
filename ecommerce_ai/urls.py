from django.urls import path, include

urlpatterns = [
    path('ai_advisor/', include('ai_advisor.urls')),
]