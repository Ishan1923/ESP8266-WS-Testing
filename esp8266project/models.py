from django.db import models


class sensordata(models.Model):
    text = models.JSONField()
    timestamp = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.timestamp} : {self.text}"
    
    class Meta:
        db_table = 'sensordata'
        indexes = [
            models.Index(fields=['timestamp']),
            models.Index(fields=['-timestamp']),
        ]


class StressPrediction(models.Model):
    """Store ML inference results"""
    user_id = models.CharField(max_length=50, db_index=True)
    ecg_value = models.FloatField(null=True, blank=True)
    gsr_value = models.FloatField(null=True, blank=True)
    temperature = models.FloatField(null=True, blank=True)
    
    stress_level = models.FloatField(help_text="0-1 scale")
    confidence = models.FloatField(help_text="0-1 scale")
    stress_label = models.CharField(
        max_length=20,
        choices=[('low', 'Low'), ('medium', 'Medium'), ('high', 'High')],
        default='medium'
    )
    
    api_latency_ms = models.IntegerField(default=0, help_text="HuggingFace API latency")
    inference_source = models.CharField(
        max_length=50,
        choices=[('huggingface', 'HuggingFace'), ('heuristic', 'Heuristic'), ('cached', 'Cached')],
        default='huggingface'
    )
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    raw_data = models.JSONField(null=True, blank=True, help_text="Full API response")
    
    def __str__(self):
        return f"{self.user_id} - {self.stress_label} ({self.stress_level:.2f}) @ {self.created_at}"
    
    class Meta:
        db_table = 'stress_predictions'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['user_id', '-created_at']),
            models.Index(fields=['-created_at']),
        ]


class QueueMetrics(models.Model):
    """Track queue performance metrics"""
    QUEUE_CHOICES = [
        ('ingestion', 'Ingestion'),
        ('inference', 'Inference'),
        ('broadcast', 'Broadcast'),
    ]
    
    queue_name = models.CharField(max_length=50, choices=QUEUE_CHOICES)
    queue_depth = models.IntegerField()
    items_processed = models.IntegerField(default=0)
    errors = models.IntegerField(default=0)
    avg_processing_time_ms = models.FloatField(default=0)
    
    recorded_at = models.DateTimeField(auto_now_add=True)
    
    def __str__(self):
        return f"{self.queue_name} - Depth: {self.queue_depth} @ {self.recorded_at}"
    
    class Meta:
        db_table = 'queue_metrics'
        ordering = ['-recorded_at']
        indexes = [
            models.Index(fields=['queue_name', '-recorded_at']),
        ]


class APICallMetrics(models.Model):
    """Track HuggingFace API performance"""
    user_id = models.CharField(max_length=50, db_index=True)
    latency_ms = models.IntegerField()
    status_code = models.IntegerField(null=True, blank=True)
    success = models.BooleanField(default=True)
    error_message = models.TextField(null=True, blank=True)
    
    called_at = models.DateTimeField(auto_now_add=True)
    
    def __str__(self):
        status = "✓" if self.success else "✗"
        return f"{status} {self.latency_ms}ms - {self.user_id}"
    
    class Meta:
        db_table = 'api_call_metrics'
        ordering = ['-called_at']
        indexes = [
            models.Index(fields=['user_id', '-called_at']),
            models.Index(fields=['-called_at']),
            models.Index(fields=['success']),
        ]