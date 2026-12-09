from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Count, OuterRef, Q, Subquery
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from apps.catalog.models import Listing
from apps.messaging.forms import MessageForm
from apps.messaging.models import Conversation, Message


@login_required
def inbox(request):
    user = request.user
    last_message = Message.objects.filter(conversation=OuterRef("pk")).order_by("-created_at", "-id")
    conversations = (
        Conversation.objects.for_user(user)
        .select_related("listing", "listing__brand", "buyer", "seller")
        .annotate(
            last_body=Subquery(last_message.values("body")[:1]),
            last_at=Subquery(last_message.values("created_at")[:1]),
            unread=Count(
                "messages",
                filter=Q(messages__read_at__isnull=True) & ~Q(messages__sender=user),
            ),
        )
        .order_by("-updated_at")
    )
    return render(request, "messaging/inbox.html", {"conversations": conversations})


@login_required
def start_conversation(request, slug):
    listing = get_object_or_404(Listing.objects.public(), slug=slug)
    if listing.seller_id == request.user.pk:
        messages.info(request, "این آگهی متعلق به خود شماست.")
        return redirect(listing.get_absolute_url())
    conversation, _created = Conversation.objects.get_or_create(
        listing=listing,
        buyer=request.user,
        defaults={"seller": listing.seller},
    )
    return redirect("messaging:detail", pk=conversation.pk)


@login_required
def conversation_detail(request, pk):
    conversation = get_object_or_404(
        Conversation.objects.select_related("listing", "listing__brand", "buyer", "seller"),
        pk=pk,
    )
    if not conversation.includes(request.user):
        raise Http404()

    if request.method == "POST":
        form = MessageForm(request.POST)
        if form.is_valid():
            message = form.save(commit=False)
            message.conversation = conversation
            message.sender = request.user
            message.save()
            conversation.save(update_fields=["updated_at"])
            return redirect("messaging:detail", pk=conversation.pk)
    else:
        form = MessageForm()

    Message.objects.filter(conversation=conversation, read_at__isnull=True).exclude(
        sender=request.user
    ).update(read_at=timezone.now())

    return render(
        request,
        "messaging/conversation.html",
        {
            "conversation": conversation,
            "listing": conversation.listing,
            "other_party": conversation.other_party(request.user),
            "chat_messages": conversation.messages.select_related("sender"),
            "form": form,
        },
    )
