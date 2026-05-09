from django.conf import settings
from django.db import models

ALGORITHM_NAMES = {
    1: 'Фильтр среднего',
    2: 'Медианный фильтр',
    3: 'Размытие по Гауссу',
    4: 'Нелокальный NLM',
    5: 'ApproxiP2EPEN',
}


class ProcessingHistory(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='processing_history',
    )
    original_filename = models.CharField(max_length=255)
    result_filename = models.CharField(max_length=255)
    algorithm = models.IntegerField()
    processed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-processed_at']
        verbose_name = 'История обработки'
        verbose_name_plural = 'История обработок'

    def __str__(self):
        return f'{self.user.username} — {self.original_filename} ({self.get_algorithm_name()})'

    def get_algorithm_name(self):
        return ALGORITHM_NAMES.get(self.algorithm, f'Алгоритм {self.algorithm}')
