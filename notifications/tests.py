from django.test import TestCase
from django.urls import reverse

from accounts.models import User
from notifications.models import Notification
from notifications.utils import send_notification


class NotificationTests(TestCase):
    def setUp(self):
        self.user1 = User.objects.create_user(
            username='notif_user1', password='password123', role=User.CUSTOMER
        )
        self.user2 = User.objects.create_user(
            username='notif_user2', password='password123', role=User.SELLER
        )

    def test_send_notification_and_mark_read_on_list(self):
        notif = send_notification(
            recipient=self.user1,
            notification_type=Notification.NEW_OFFER,
            title='Test Alert',
            message='You have a new offer.',
            link='/offers/',
        )
        self.assertFalse(notif.is_read)

        self.client.force_login(self.user1)
        response = self.client.get(reverse('notifications:list'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Test Alert')

        notif.refresh_from_db()
        self.assertTrue(notif.is_read)

    def test_mark_all_read_only_affects_current_user(self):
        n1 = send_notification(self.user1, Notification.PAYMENT_STATUS, 'U1', 'Msg 1')
        n2 = send_notification(self.user2, Notification.PAYMENT_STATUS, 'U2', 'Msg 2')

        self.client.force_login(self.user1)
        response = self.client.post(reverse('notifications:mark_all_read'))
        self.assertEqual(response.status_code, 302)

        n1.refresh_from_db()
        n2.refresh_from_db()
        self.assertTrue(n1.is_read)
        self.assertFalse(n2.is_read)
