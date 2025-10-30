from rest_framework import viewsets, status, mixins
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.response import Response
from rest_framework.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework.filters import SearchFilter, OrderingFilter

from .models import Event, RSVP, Review
from .serializers import (
    EventSerializer, EventCreateUpdateSerializer,
    RSVPSerializer, ReviewSerializer
)
from .permissions import IsOrganizerOrReadOnly, IsInvitedOrPublic
from .tasks import send_event_notification

class EventViewSet(viewsets.ModelViewSet):
    queryset = Event.objects.select_related('organizer').prefetch_related('invited').all()
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = ['is_public', 'location', 'organizer__username']
    search_fields = ['title', 'description', 'location', 'organizer__username']
    ordering_fields = ['start_time', 'created_at']
    ordering = ['-start_time']

    def get_permissions(self):
        if self.action in ['create']:
            return [IsAuthenticated()]
        if self.action in ['update', 'partial_update', 'destroy']:
            return [IsAuthenticated(), IsOrganizerOrReadOnly()]
        if self.action in ['retrieve']:
            return [IsInvitedOrPublic()]
        return [AllowAny()]

    def get_serializer_class(self):
        if self.action in ['create', 'update', 'partial_update']:
            return EventCreateUpdateSerializer
        return EventSerializer

    def perform_create(self, serializer):
        event = serializer.save(organizer=self.request.user)
        invited_ids = [u.id for u in event.invited.all()]
        # schedule async email to invited users
        if invited_ids:
            subject = f"You are invited to: {event.title}"
            message = f"Event '{event.title}' created by {self.request.user.username}.\nDetails: {event.description}"
            send_event_notification.delay(event.id, subject, message, invited_ids)
        return event

    def perform_update(self, serializer):
        event = serializer.save()
        invited_ids = [u.id for u in event.invited.all()]
        if invited_ids:
            subject = f"Event updated: {event.title}"
            message = f"Event '{event.title}' was updated by {self.request.user.username}.\nCheck details."
            send_event_notification.delay(event.id, subject, message, invited_ids)
        return event

    def get_queryset(self):
        qs = super().get_queryset()
        if self.action == 'list':
            user = self.request.user
            public_qs = qs.filter(is_public=True)
            if user.is_authenticated:
                invited_qs = qs.filter(invited=user)
                org_qs = qs.filter(organizer=user)
                return (public_qs | invited_qs | org_qs).distinct()
            return public_qs
        return qs

    @action(detail=True, methods=['post'], permission_classes=[IsAuthenticated])
    def rsvp(self, request, pk=None):
        event = self.get_object()
        data = request.data.copy()
        data['event'] = event.id  # ✅ ensure event ID present

        serializer = RSVPSerializer(
            data=data,
            context={'request': request}
        )
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)



class RSVPViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    serializer_class = RSVPSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        qs = RSVP.objects.all()
        event_id = self.request.query_params.get('event')
        if event_id:
            qs = qs.filter(event__id=event_id)
        return qs

    @action(detail=True, methods=['patch'], permission_classes=[IsAuthenticated])
    def update_status(self, request, pk=None):
        rsvp = get_object_or_404(RSVP, pk=pk)
        if rsvp.user != request.user and rsvp.event.organizer != request.user:
            return Response({'detail': 'Not allowed.'}, status=status.HTTP_403_FORBIDDEN)
        status_val = request.data.get('status')
        if status_val not in dict(RSVP.STATUS_CHOICES):
            return Response({'status': 'Invalid status'}, status=status.HTTP_400_BAD_REQUEST)
        rsvp.status = status_val
        rsvp.save()
        return Response(RSVPSerializer(rsvp).data)

class ReviewViewSet(viewsets.ModelViewSet):
    serializer_class = ReviewSerializer
    permission_classes = [AllowAny]
    filter_backends = [DjangoFilterBackend, OrderingFilter]
    filterset_fields = ['event']
    ordering = ['-created_at']

    def get_permissions(self):
        if self.action in ['create']:
            return [IsAuthenticated()]
        return [AllowAny()]

    def get_queryset(self):
        qs = Review.objects.select_related('user', 'event').all()
        event_id = self.request.query_params.get('event')
        if event_id:
            qs = qs.filter(event__id=event_id)
        return qs

    def perform_create(self, serializer):
        event_id = self.kwargs.get('event_pk') or self.request.data.get('event')
        if event_id:
            event = get_object_or_404(Event, pk=event_id)
            if not event.is_public and self.request.user not in event.invited.all() and event.organizer != self.request.user:
                raise PermissionDenied("Cannot review a private event you aren't invited to.")
            serializer.save(user=self.request.user, event=event)
        else:
            serializer.save(user=self.request.user)
    
    @action(detail=True, methods=['post'], permission_classes=[IsAuthenticated])
    def reviews(self, request, pk=None):
        event = self.get_object()
        serializer = ReviewSerializer(
            data=request.data,
            context={'request': request}
        )
        if serializer.is_valid():
            serializer.save(event=event)  # attach event manually here
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)



