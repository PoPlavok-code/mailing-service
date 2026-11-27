from django.db import models
from django.core.exceptions import ValidationError
from django.utils import timezone
from django.contrib.auth.models import User


class Client(models.Model):
    email = models.EmailField('Email', unique=True)
    full_name = models.CharField('Ф. И. О.', max_length=200)
    comment = models.TextField('Комментарий', blank=True)
    owner = models.ForeignKey(User, on_delete=models.CASCADE, related_name='clients', null=True, blank=True)

    class Meta:
        verbose_name = 'Получатель'
        verbose_name_plural = 'Получатели'
        ordering = ['full_name']

    def __str__(self):
        return f'{self.full_name} <{self.email}>'


class Message(models.Model):
    subject = models.CharField('Тема письма', max_length=255)
    body = models.TextField('Тело письма')
    owner = models.ForeignKey(User, on_delete=models.CASCADE, related_name='messages', null=True, blank=True)

    class Meta:
        verbose_name = 'Сообщение'
        verbose_name_plural = 'Сообщения'
        ordering = ['-id']

    def __str__(self):
        return self.subject


class Mailing(models.Model):
    start_time = models.DateTimeField('Дата и время начала')
    end_time = models.DateTimeField('Дата и время окончания')
    message = models.ForeignKey(Message, on_delete=models.CASCADE, verbose_name='Сообщение', related_name='mailings')
    recipients = models.ManyToManyField(Client, verbose_name='Получатели', related_name='mailings')
    owner = models.ForeignKey(User, on_delete=models.CASCADE, related_name='mailings', null=True, blank=True)
    is_active = models.BooleanField('Активна', default=True)

    class Meta:
        verbose_name = 'Рассылка'
        verbose_name_plural = 'Рассылки'
        ordering = ['-start_time']

    def clean(self):
        super().clean()
        if self.start_time and self.start_time < timezone.now():
            raise ValidationError('Дата начала не может быть в прошлом')
        if self.start_time and self.end_time and self.start_time >= self.end_time:
            raise ValidationError('Дата начала должна быть раньше даты окончания')

    @property
    def status(self):
        if not self.is_active:
            return 'Завершена'
        now = timezone.now()
        if now < self.start_time:
            return 'Создана'
        elif now > self.end_time:
            return 'Завершена'
        return 'Запущена'

    def __str__(self):
        return f'Рассылка #{self.pk} ({self.status})'


class MailingAttempt(models.Model):
    class Status(models.TextChoices):
        SUCCESS = 'Успешно', 'Успешно'
        FAILURE = 'Не успешно', 'Не успешно'

    mailing = models.ForeignKey(Mailing, on_delete=models.CASCADE, verbose_name='Рассылка', related_name='attempts')
    attempt_time = models.DateTimeField('Дата и время попытки', auto_now_add=True)
    status = models.CharField('Статус', max_length=20, choices=Status.choices)
    server_response = models.TextField('Ответ почтового сервера', blank=True)

    class Meta:
        verbose_name = 'Попытка рассылки'
        verbose_name_plural = 'Попытки рассылок'
        ordering = ['-attempt_time']

    def __str__(self):
        return f'Попытка #{self.pk} — {self.status}'
