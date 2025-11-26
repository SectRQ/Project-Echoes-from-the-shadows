"""
URL configuration for EFS project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path

from dashboard.views import dashboard, stream_proxy, scan_network, add_stream, remove_stream, list_streams, camera_command, capture_snapshot, upload_snapshot

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', dashboard, name='dashboard'),
    path('camera-proxy/', stream_proxy, name='camera-proxy'),
    path('camera-cmd/', camera_command, name='camera-cmd'),
    path('scan-network/', scan_network, name='scan-network'),
    # stream pool API
    path('streams/add/', add_stream, name='streams-add'),
    path('streams/remove/', remove_stream, name='streams-remove'),
    path('streams/list/', list_streams, name='streams-list'),
    path('streams/capture/', capture_snapshot, name='streams-capture'),
    path('streams/upload/', upload_snapshot, name='streams-upload'),
]