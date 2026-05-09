from django.contrib import admin

from .models import ProcessingHistory


@admin.register(ProcessingHistory)
class ProcessingHistoryAdmin(admin.ModelAdmin):
    list_display = ['user', 'original_filename', 'algorithm_display', 'processed_at']
    list_filter = ['algorithm', 'processed_at', 'user']
    search_fields = ['user__username', 'original_filename']
    readonly_fields = ['processed_at']

    @admin.display(description='Алгоритм')
    def algorithm_display(self, obj):
        return obj.get_algorithm_name()
