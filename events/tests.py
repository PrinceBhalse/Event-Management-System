from django.urls import reverse
from rest_framework.test import APITestCase
from django.contrib.auth import get_user_model
from rest_framework import status
from .models import Event, RSVP, Review
from .tasks import send_event_notification

User = get_user_model()

class EventAPITestCase(APITestCase):
    def setUp(self):
        self.user1 = User.objects.create_user(username='alice', password='pass123', email='alice@example.com')
        self.user2 = User.objects.create_user(username='bob', password='pass123', email='bob@example.com')
        # obtain tokens
        resp = self.client.post(reverse('token_obtain_pair'), {'username': 'alice', 'password':'pass123'}, format='json')
        self.assertEqual(resp.status_code, 200)
        self.alice_token = resp.data['access']

        resp2 = self.client.post(reverse('token_obtain_pair'), {'username': 'bob', 'password':'pass123'}, format='json')
        self.bob_token = resp2.data['access']

    def test_create_event_and_permissions(self):
        url = reverse('event-list')
        data = {
            "title": "Test Event",
            "description": "desc",
            "location": "Mumbai",
            "start_time": "2025-11-05T18:00:00Z",
            "end_time": "2025-11-05T20:00:00Z",
            "is_public": False,
            "invited": [self.user2.id],
        }
        # unauth should not create
        r = self.client.post(url, data, format='json')
        self.assertEqual(r.status_code, status.HTTP_401_UNAUTHORIZED)
        # auth create
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.alice_token}')
        r = self.client.post(url, data, format='json')
        self.assertIn(r.status_code, (status.HTTP_201_CREATED, status.HTTP_200_OK))
        event_id = r.data['id']
        event = Event.objects.get(id=event_id)
        self.assertEqual(event.organizer, self.user1)
        # bob can retrieve (invited)
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.bob_token}')
        r = self.client.get(reverse('event-detail', args=[event_id]))
        self.assertEqual(r.status_code, status.HTTP_200_OK)
        # a random user cannot retrieve if not invited; create user3
        user3 = User.objects.create_user(username='carol', password='p')
        resp3 = self.client.post(reverse('token_obtain_pair'), {'username': 'carol', 'password':'p'}, format='json')
        token3 = resp3.data['access']
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {token3}')
        r = self.client.get(reverse('event-detail', args=[event_id]))
        self.assertEqual(r.status_code, status.HTTP_403_FORBIDDEN)

    def test_rsvp_flow(self):
        # create a public event by alice
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.alice_token}')
        r = self.client.post(reverse('event-list'), {
            "title": "Public Event",
            "description": "desc",
            "location": "Delhi",
            "start_time": "2025-12-01T10:00:00Z",
            "end_time": "2025-12-01T12:00:00Z",
            "is_public": True
        }, format='json')
        self.assertEqual(r.status_code, status.HTTP_201_CREATED)
        event_id = r.data['id']
        # bob RSVPs
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.bob_token}')
        r = self.client.post(reverse('event-rsvp', args=[event_id]), {"status": "Going"}, format='json')
        self.assertEqual(r.status_code, status.HTTP_200_OK)
        # check RSVP exists
        rsvp = RSVP.objects.get(event__id=event_id, user=self.user2)
        self.assertEqual(rsvp.status, 'Going')

    def test_review_flow(self):
        # alice creates public event
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.alice_token}')
        r = self.client.post(reverse('event-list'), {
            "title": "Reviewable",
            "description": "desc",
            "location": "Online",
            "start_time": "2026-01-01T18:00:00Z",
            "end_time": "2026-01-01T20:00:00Z",
            "is_public": True
        }, format='json')
        event_id = r.data['id']
        # bob posts review
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.bob_token}')
        rr = self.client.post(reverse('event-reviews', args=[event_id]), {"rating":5, "comment":"Great!"}, format='json')
        self.assertEqual(rr.status_code, status.HTTP_201_CREATED)
        review = Review.objects.get(event__id=event_id, user=self.user2)
        self.assertEqual(review.rating, 5)

    def test_celery_task_send_mail(self):
        # run task synchronously via apply
        result = send_event_notification.apply(args=(None, 'subj', 'msg', [self.user1.id, self.user2.id]))
        self.assertIn('sent_to', result.result)
