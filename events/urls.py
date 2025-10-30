from rest_framework.routers import DefaultRouter
from django.urls import path, include
from .views import EventViewSet, RSVPViewSet, ReviewViewSet

router = DefaultRouter()
router.register(r'events', EventViewSet, basename='event')
router.register(r'rsvps', RSVPViewSet, basename='rsvp')
router.register(r'reviews', ReviewViewSet, basename='review')

urlpatterns = [
    path('', include(router.urls)),
    path('events/<int:event_pk>/reviews/', ReviewViewSet.as_view({'get': 'list', 'post': 'create'}), name='event-reviews'),
    path('events/<int:event_id>/rsvp/<int:pk>/', RSVPViewSet.as_view({'patch': 'update_status'}), name='event-rsvp-update'),
]
