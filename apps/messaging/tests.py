from channels.testing import WebsocketCommunicator
from django.test import TestCase, TransactionTestCase
from django.urls import reverse

from apps.accounts.models import User
from apps.catalog.models import Brand, Listing
from apps.catalog.test_dashboard import make_listing, make_user
from apps.messaging.consumers import ConversationConsumer
from apps.messaging.models import Conversation, Message


class ConversationFixtureMixin:
    @classmethod
    def build_fixture(cls):
        cls.brand = Brand.objects.create(name="Xiaomi", slug="xiaomi", group="xiaomi")
        cls.seller = make_user("09121110001")
        cls.buyer = make_user("09121110002", role=User.Role.BUYER)
        cls.stranger = make_user("09121110003", role=User.Role.BUYER)
        cls.listing = make_listing(cls.seller, cls.brand, "note-13", Listing.Status.PUBLISHED, model_name="Redmi Note 13")


class MessagingViewTests(ConversationFixtureMixin, TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.build_fixture()

    def test_start_creates_single_conversation_and_redirects(self):
        self.client.force_login(self.buyer)
        url = reverse("messaging:start", args=[self.listing.slug])
        first = self.client.get(url)
        second = self.client.get(url)
        self.assertEqual(Conversation.objects.count(), 1)
        conversation = Conversation.objects.get()
        self.assertEqual(conversation.buyer, self.buyer)
        self.assertEqual(conversation.seller, self.seller)
        self.assertRedirects(first, reverse("messaging:detail", args=[conversation.pk]))
        self.assertRedirects(second, reverse("messaging:detail", args=[conversation.pk]))

    def test_seller_cannot_start_conversation_with_self(self):
        self.client.force_login(self.seller)
        response = self.client.get(reverse("messaging:start", args=[self.listing.slug]))
        self.assertRedirects(response, self.listing.get_absolute_url())
        self.assertEqual(Conversation.objects.count(), 0)

    def test_anonymous_user_is_sent_to_login(self):
        response = self.client.get(reverse("messaging:start", args=[self.listing.slug]))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("accounts:login"), response["Location"])
        self.assertEqual(Conversation.objects.count(), 0)

    def test_stranger_cannot_open_conversation(self):
        conversation = Conversation.objects.create(listing=self.listing, buyer=self.buyer, seller=self.seller)
        self.client.force_login(self.stranger)
        response = self.client.get(reverse("messaging:detail", args=[conversation.pk]))
        self.assertEqual(response.status_code, 404)

    def test_post_message_saves_and_redirects(self):
        conversation = Conversation.objects.create(listing=self.listing, buyer=self.buyer, seller=self.seller)
        self.client.force_login(self.buyer)
        response = self.client.post(
            reverse("messaging:detail", args=[conversation.pk]),
            {"body": "سلام، هنوز موجود است؟"},
        )
        self.assertRedirects(response, reverse("messaging:detail", args=[conversation.pk]))
        message = Message.objects.get()
        self.assertEqual(message.sender, self.buyer)
        self.assertEqual(message.body, "سلام، هنوز موجود است؟")

    def test_empty_message_is_rejected(self):
        conversation = Conversation.objects.create(listing=self.listing, buyer=self.buyer, seller=self.seller)
        self.client.force_login(self.buyer)
        response = self.client.post(reverse("messaging:detail", args=[conversation.pk]), {"body": "   "})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Message.objects.count(), 0)

    def test_opening_conversation_marks_incoming_messages_read(self):
        conversation = Conversation.objects.create(listing=self.listing, buyer=self.buyer, seller=self.seller)
        Message.objects.create(conversation=conversation, sender=self.buyer, body="پیام اول")
        self.client.force_login(self.seller)
        self.assertEqual(self.client.get(reverse("messaging:inbox")).context["unread_messages_count"], 1)
        self.client.get(reverse("messaging:detail", args=[conversation.pk]))
        self.assertEqual(Message.objects.filter(read_at__isnull=True).count(), 0)
        self.assertEqual(self.client.get(reverse("messaging:inbox")).context["unread_messages_count"], 0)

    def test_inbox_lists_only_own_conversations(self):
        Conversation.objects.create(listing=self.listing, buyer=self.buyer, seller=self.seller)
        self.client.force_login(self.stranger)
        response = self.client.get(reverse("messaging:inbox"))
        self.assertEqual(len(response.context["conversations"]), 0)

    def test_listing_detail_shows_message_button_for_buyer_only(self):
        self.client.force_login(self.buyer)
        response = self.client.get(self.listing.get_absolute_url())
        self.assertContains(response, reverse("messaging:start", args=[self.listing.slug]))

        self.client.force_login(self.seller)
        response = self.client.get(self.listing.get_absolute_url())
        self.assertNotContains(response, reverse("messaging:start", args=[self.listing.slug]))


class ConversationConsumerTests(ConversationFixtureMixin, TransactionTestCase):
    def setUp(self):
        self.build_fixture()
        self.conversation = Conversation.objects.create(listing=self.listing, buyer=self.buyer, seller=self.seller)

    def communicator(self, user):
        comm = WebsocketCommunicator(ConversationConsumer.as_asgi(), f"/ws/messages/{self.conversation.pk}/")
        comm.scope["user"] = user
        comm.scope["url_route"] = {"kwargs": {"pk": str(self.conversation.pk)}}
        return comm

    async def test_participant_sends_and_receives_message(self):
        comm = self.communicator(self.buyer)
        connected, _ = await comm.connect()
        self.assertTrue(connected)

        await comm.send_json_to({"body": "قیمت نهایی چقدر است؟"})
        event = await comm.receive_json_from()
        self.assertEqual(event["type"], "message")
        self.assertEqual(event["body"], "قیمت نهایی چقدر است؟")
        self.assertEqual(event["sender_id"], self.buyer.pk)
        await comm.disconnect()

    async def test_stranger_is_rejected(self):
        comm = self.communicator(self.stranger)
        connected, _ = await comm.connect()
        self.assertFalse(connected)

    async def test_anonymous_is_rejected(self):
        from django.contrib.auth.models import AnonymousUser

        comm = self.communicator(AnonymousUser())
        connected, _ = await comm.connect()
        self.assertFalse(connected)

    async def test_invalid_body_returns_error_without_saving(self):
        comm = self.communicator(self.seller)
        connected, _ = await comm.connect()
        self.assertTrue(connected)

        await comm.send_json_to({"body": "   "})
        event = await comm.receive_json_from()
        self.assertEqual(event["type"], "error")
        await comm.disconnect()
        self.assertEqual(await Message.objects.acount(), 0)
