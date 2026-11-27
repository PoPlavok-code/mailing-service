from django.views.generic import (
    ListView, CreateView, UpdateView, DeleteView,
    TemplateView, View, DetailView
)
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.contrib.auth.decorators import login_required
from django.contrib.auth import login
from django.http import HttpResponseRedirect, HttpResponseForbidden
from django.urls import reverse, reverse_lazy
from django.core.mail import send_mail
from django.core.cache import cache
from django.utils.decorators import method_decorator
from django.views.decorators.cache import cache_page
from .models import Client, Message, Mailing, MailingAttempt
from .forms import UserRegisterForm
from django.utils import timezone


# ==================== ГЛАВНАЯ ====================

class HomeView(TemplateView):
    template_name = 'mailing/home.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        # Кеширование статистики на 60 секунд
        context['total_mailings'] = cache.get_or_set(
            'total_mailings', Mailing.objects.count, 60
        )
        now = timezone.now()
        context['active_mailings'] = cache.get_or_set(
            'active_mailings',
            lambda: Mailing.objects.filter(start_time__lte=now, end_time__gte=now).count(),
            60
        )
        context['total_clients'] = cache.get_or_set(
            'total_clients', Client.objects.count, 60
        )
        return context


# ==================== КЛИЕНТЫ ====================

class ClientListView(LoginRequiredMixin, ListView):
    model = Client
    template_name = 'mailing/client_list.html'
    context_object_name = 'clients'

    def get_queryset(self):
        # Обычные пользователи видят только своих клиентов
        if self.request.user.is_staff:
            return Client.objects.all()
        return Client.objects.filter(owner=self.request.user)


class ClientCreateView(LoginRequiredMixin, CreateView):
    model = Client
    template_name = 'mailing/client_form.html'
    fields = ['email', 'full_name', 'comment']
    success_url = reverse_lazy('mailing:client_list')

    def form_valid(self, form):
        form.instance.owner = self.request.user
        return super().form_valid(form)


class ClientUpdateView(LoginRequiredMixin, UserPassesTestMixin, UpdateView):
    model = Client
    template_name = 'mailing/client_form.html'
    fields = ['email', 'full_name', 'comment']
    success_url = reverse_lazy('mailing:client_list')

    def test_func(self):
        obj = self.get_object()
        return self.request.user == obj.owner or self.request.user.is_staff


class ClientDeleteView(LoginRequiredMixin, UserPassesTestMixin, DeleteView):
    model = Client
    template_name = 'mailing/client_confirm_delete.html'
    success_url = reverse_lazy('mailing:client_list')

    def test_func(self):
        obj = self.get_object()
        return self.request.user == obj.owner or self.request.user.is_staff


# ==================== СООБЩЕНИЯ ====================

class MessageListView(LoginRequiredMixin, ListView):
    model = Message
    template_name = 'mailing/message_list.html'
    context_object_name = 'messages'

    def get_queryset(self):
        if self.request.user.is_staff:
            return Message.objects.all()
        return Message.objects.filter(owner=self.request.user)


class MessageCreateView(LoginRequiredMixin, CreateView):
    model = Message
    template_name = 'mailing/message_form.html'
    fields = ['subject', 'body']
    success_url = reverse_lazy('mailing:message_list')

    def form_valid(self, form):
        form.instance.owner = self.request.user
        return super().form_valid(form)


class MessageUpdateView(LoginRequiredMixin, UserPassesTestMixin, UpdateView):
    model = Message
    template_name = 'mailing/message_form.html'
    fields = ['subject', 'body']
    success_url = reverse_lazy('mailing:message_list')

    def test_func(self):
        obj = self.get_object()
        return self.request.user == obj.owner or self.request.user.is_staff


class MessageDeleteView(LoginRequiredMixin, UserPassesTestMixin, DeleteView):
    model = Message
    template_name = 'mailing/message_confirm_delete.html'
    success_url = reverse_lazy('mailing:message_list')

    def test_func(self):
        obj = self.get_object()
        return self.request.user == obj.owner or self.request.user.is_staff


# ==================== РАССЫЛКИ ====================

class MailingListView(LoginRequiredMixin, ListView):
    model = Mailing
    template_name = 'mailing/mailing_list.html'
    context_object_name = 'mailings'

    def get_queryset(self):
        if self.request.user.is_staff:
            return Mailing.objects.all()
        return Mailing.objects.filter(owner=self.request.user)


class MailingCreateView(LoginRequiredMixin, CreateView):
    model = Mailing
    template_name = 'mailing/mailing_form.html'
    fields = ['start_time', 'end_time', 'message', 'recipients']
    success_url = reverse_lazy('mailing:mailing_list')

    def get_form(self, form_class=None):
        form = super().get_form(form_class)
        if not self.request.user.is_staff:
            form.fields['recipients'].queryset = Client.objects.filter(owner=self.request.user)
            form.fields['message'].queryset = Message.objects.filter(owner=self.request.user)
        return form

    def form_valid(self, form):
        form.instance.owner = self.request.user
        return super().form_valid(form)


class MailingUpdateView(LoginRequiredMixin, UserPassesTestMixin, UpdateView):
    model = Mailing
    template_name = 'mailing/mailing_form.html'
    fields = ['start_time', 'end_time', 'message', 'recipients']
    success_url = reverse_lazy('mailing:mailing_list')

    def test_func(self):
        obj = self.get_object()
        return self.request.user == obj.owner or self.request.user.is_staff

    def get_form(self, form_class=None):
        form = super().get_form(form_class)
        if not self.request.user.is_staff:
            form.fields['recipients'].queryset = Client.objects.filter(owner=self.request.user)
            form.fields['message'].queryset = Message.objects.filter(owner=self.request.user)
        return form

class MailingDeleteView(LoginRequiredMixin, UserPassesTestMixin, DeleteView):
    model = Mailing
    template_name = 'mailing/mailing_confirm_delete.html'
    success_url = reverse_lazy('mailing:mailing_list')

    def test_func(self):
        obj = self.get_object()
        return self.request.user == obj.owner or self.request.user.is_staff


class MailingDetailView(LoginRequiredMixin, DetailView):
    model = Mailing
    template_name = 'mailing/mailing_detail.html'
    context_object_name = 'mailing'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['attempts'] = self.object.attempts.all()
        # Статистика по рассылке
        context['success_count'] = self.object.attempts.filter(status='Успешно').count()
        context['fail_count'] = self.object.attempts.filter(status='Не успешно').count()
        return context


class MailingSendView(LoginRequiredMixin, View):
    def post(self, request, pk):
        mailing = Mailing.objects.get(pk=pk)
        now = timezone.now()

        if now < mailing.start_time:
            messages.error(request, f'Рассылка ещё не началась. Старт: {mailing.start_time}')
            return HttpResponseRedirect(reverse('mailing:mailing_list'))

        if now > mailing.end_time:
            messages.error(request, f'Время рассылки истекло. Окончание: {mailing.end_time}')
            return HttpResponseRedirect(reverse('mailing:mailing_list'))

        recipients = mailing.recipients.all()
        sent = 0
        failed = 0

        for client in recipients:
            try:
                send_mail(
                    subject=mailing.message.subject,
                    message=mailing.message.body,
                    from_email='noreply@mysite.ru',
                    recipient_list=[client.email],
                    fail_silently=False,
                )
                MailingAttempt.objects.create(
                    mailing=mailing,
                    status=MailingAttempt.Status.SUCCESS,
                    server_response='Письмо успешно отправлено',
                )
                sent += 1
            except Exception as e:
                MailingAttempt.objects.create(
                    mailing=mailing,
                    status=MailingAttempt.Status.FAILURE,
                    server_response=str(e),
                )
                failed += 1

        # Очистка кеша после отправки
        cache.delete('total_mailings')
        cache.delete('active_mailings')
        cache.delete('total_clients')

        messages.success(request, f'Рассылка #{mailing.pk}: отправлено {sent}, ошибок {failed}')
        return HttpResponseRedirect(reverse('mailing:mailing_detail', kwargs={'pk': pk}))


# ==================== СТАТИСТИКА ====================

class StatsView(LoginRequiredMixin, TemplateView):
    template_name = 'mailing/stats.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        user = self.request.user

        if user.is_staff:
            mailings = Mailing.objects.all()
            attempts = MailingAttempt.objects.all()
        else:
            mailings = Mailing.objects.filter(owner=user)
            attempts = MailingAttempt.objects.filter(mailing__owner=user)

        context['total_mailings'] = mailings.count()
        context['success_attempts'] = attempts.filter(status='Успешно').count()
        context['fail_attempts'] = attempts.filter(status='Не успешно').count()
        context['total_attempts'] = attempts.count()
        context['mailings'] = mailings
        return context


# ==================== АУТЕНТИФИКАЦИЯ ====================

from django.contrib.auth.views import (
    LoginView, LogoutView, PasswordResetView,
    PasswordResetDoneView, PasswordResetConfirmView, PasswordResetCompleteView
)


class RegisterView(CreateView):
    form_class = UserRegisterForm
    template_name = 'mailing/register.html'
    success_url = reverse_lazy('mailing:login')

    def form_valid(self, form):
        response = super().form_valid(form)
        send_mail(
            subject='Подтверждение регистрации',
            message=f'Здравствуйте, {form.instance.username}!\n\n'
                    f'Ваш аккаунт создан. Логин: {form.instance.username}',
            from_email='noreply@mysite.ru',
            recipient_list=[form.instance.email],
            fail_silently=True,
        )
        messages.success(self.request, 'Регистрация успешна! Войдите в систему.')
        return response


class CustomLoginView(LoginView):
    template_name = 'mailing/login.html'
    redirect_authenticated_user = True


class CustomLogoutView(LogoutView):
    next_page = '/'


class CustomPasswordResetView(PasswordResetView):
    template_name = 'mailing/password_reset.html'
    email_template_name = 'mailing/password_reset_email.html'
    subject_template_name = 'mailing/password_reset_subject.txt'
    success_url = reverse_lazy('mailing:password_reset_done')


class CustomPasswordResetDoneView(PasswordResetDoneView):
    template_name = 'mailing/password_reset_done.html'


class CustomPasswordResetConfirmView(PasswordResetConfirmView):
    template_name = 'mailing/password_reset_confirm.html'
    success_url = reverse_lazy('mailing:password_reset_complete')


class CustomPasswordResetCompleteView(PasswordResetCompleteView):
    template_name = 'mailing/password_reset_complete.html'

# ==================== СТАТИСТИКА ====================
from django.contrib.auth.mixins import LoginRequiredMixin

class StatsView(LoginRequiredMixin, TemplateView):
    template_name = 'mailing/stats.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        user = self.request.user

        if user.is_staff:
            mailings = Mailing.objects.all()
            attempts = MailingAttempt.objects.all()
        else:
            mailings = Mailing.objects.filter(owner=user)
            attempts = MailingAttempt.objects.filter(mailing__owner=user)

        context['total_mailings'] = mailings.count()
        context['success_attempts'] = attempts.filter(status='Успешно').count()
        context['fail_attempts'] = attempts.filter(status='Не успешно').count()
        context['total_attempts'] = attempts.count()
        context['mailings'] = mailings
        return context


# ==================== АУТЕНТИФИКАЦИЯ ====================
from django.contrib.auth.views import (
    LoginView, LogoutView, PasswordResetView,
    PasswordResetDoneView, PasswordResetConfirmView, PasswordResetCompleteView
)

class RegisterView(CreateView):
    form_class = UserRegisterForm
    template_name = 'mailing/register.html'
    success_url = reverse_lazy('mailing:login')

    def form_valid(self, form):
        response = super().form_valid(form)
        send_mail(
            subject='Подтверждение регистрации',
            message=f'Здравствуйте, {form.instance.username}!\n\nВаш аккаунт создан. Логин: {form.instance.username}',
            from_email='noreply@mysite.ru',
            recipient_list=[form.instance.email],
            fail_silently=True,
        )
        messages.success(self.request, 'Регистрация успешна! Войдите в систему.')
        return response


class CustomLoginView(LoginView):
    template_name = 'mailing/login.html'
    redirect_authenticated_user = True


class CustomLogoutView(LogoutView):
    next_page = '/'


class CustomPasswordResetView(PasswordResetView):
    template_name = 'mailing/password_reset.html'
    email_template_name = 'mailing/password_reset_email.html'
    subject_template_name = 'mailing/password_reset_subject.txt'
    success_url = reverse_lazy('mailing:password_reset_done')


class CustomPasswordResetDoneView(PasswordResetDoneView):
    template_name = 'mailing/password_reset_done.html'


class CustomPasswordResetConfirmView(PasswordResetConfirmView):
    template_name = 'mailing/password_reset_confirm.html'
    success_url = reverse_lazy('mailing:password_reset_complete')


class CustomPasswordResetCompleteView(PasswordResetCompleteView):
    template_name = 'mailing/password_reset_complete.html'