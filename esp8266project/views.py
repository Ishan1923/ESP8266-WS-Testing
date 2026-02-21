from django.http import HttpResponse, JsonResponse
from django.shortcuts import render
from rest_framework.decorators import api_view
from rest_framework.response import Response
from django.views.decorators.csrf import csrf_exempt

from .models import sensordata, StressPrediction, APICallMetrics
from .monitoring import MonitoringManager
from .queues import QueueManager

import json


@csrf_exempt
@api_view(['POST'])
def recieve_sensor_data(request):
    if request.method == 'POST':
        data = request.data
        sensordata.objects.create(text=data['text'])
    return Response({'status': 'success'})


def Home(request):
    """Redirect to monitoring dashboard"""
    return render(request, 'monitoring_dashboard.html')


@api_view(['GET'])
def monitoring_dashboard(request):
    """Render monitoring dashboard"""
    return render(request, 'monitoring_dashboard.html')


@api_view(['GET'])
def get_monitoring_data(request):
    """Get real-time monitoring data"""
    try:
        dashboard_data = MonitoringManager.get_dashboard_data()
        return Response(dashboard_data)
    except Exception as e:
        return Response({"error": str(e)}, status=500)


@api_view(['GET'])
def get_queue_status(request):
    """Get current queue status"""
    try:
        queue_depths = QueueManager.get_all_queue_depths()
        return Response({
            "status": "ok",
            "queues": queue_depths,
            "timestamp": str(__import__('django.utils.timezone', fromlist=['now']).now())
        })
    except Exception as e:
        return Response({"error": str(e)}, status=500)


@api_view(['GET'])
def get_predictions(request, user_id=None):
    """Get predictions for a user or all recent predictions"""
    try:
        limit = int(request.query_params.get('limit', 10))
        
        if user_id:
            predictions = StressPrediction.objects.filter(user_id=user_id).order_by('-created_at')[:limit]
        else:
            predictions = StressPrediction.objects.order_by('-created_at')[:limit]
        
        data = [
            {
                "user_id": p.user_id,
                "stress_level": p.stress_level,
                "confidence": p.confidence,
                "label": p.stress_label,
                "latency_ms": p.api_latency_ms,
                "created_at": p.created_at.isoformat(),
            }
            for p in predictions
        ]
        
        return Response(data)
    except Exception as e:
        return Response({"error": str(e)}, status=500)


@api_view(['GET'])
def get_sensor_data_stream(request, user_id):
    """Get recent sensor data for a user"""
    try:
        limit = int(request.query_params.get('limit', 50))
        
        sensor_records = sensordata.objects.order_by('-timestamp')[:limit]
        
        data = [
            {
                "timestamp": s.timestamp.isoformat(),
                **s.text
            }
            for s in sensor_records
            if s.text.get('u_id') == user_id
        ][:limit]
        
        return Response(data)
    except Exception as e:
        return Response({"error": str(e)}, status=500)


@api_view(['GET'])
def get_api_metrics(request):
    """Get HuggingFace API call metrics"""
    try:
        limit = int(request.query_params.get('limit', 100))
        user_id = request.query_params.get('user_id', None)
        
        if user_id:
            metrics = APICallMetrics.objects.filter(user_id=user_id).order_by('-called_at')[:limit]
        else:
            metrics = APICallMetrics.objects.order_by('-called_at')[:limit]
        
        # Calculate stats
        total_calls = len(metrics)
        successful_calls = metrics.filter(success=True).count()
        failed_calls = total_calls - successful_calls
        avg_latency = sum(m.latency_ms for m in metrics) / total_calls if total_calls > 0 else 0
        
        data = {
            "total_calls": total_calls,
            "successful": successful_calls,
            "failed": failed_calls,
            "success_rate": round(successful_calls / total_calls * 100, 2) if total_calls > 0 else 0,
            "avg_latency_ms": round(avg_latency, 2),
            "calls": [
                {
                    "user_id": m.user_id,
                    "latency_ms": m.latency_ms,
                    "status_code": m.status_code,
                    "success": m.success,
                    "called_at": m.called_at.isoformat(),
                }
                for m in metrics
            ]
        }
        
        return Response(data)
    except Exception as e:
        return Response({"error": str(e)}, status=500)


@api_view(['GET'])
def get_cache_stats(request):
    """Get cache hit/miss statistics"""
    try:
        from .cache import CacheManager
        stats = CacheManager.get_cache_stats()
        return Response(stats)
    except Exception as e:
        return Response({"error": str(e)}, status=500)


@api_view(['POST'])
def clear_queues(request):
    """Clear all queues (for testing/maintenance)"""
    try:
        if not request.user.is_staff:
            return Response({"error": "Unauthorized"}, status=403)
        
        result = QueueManager.clear_all_queues()
        return Response({"status": "cleared" if result else "failed"})
    except Exception as e:
        return Response({"error": str(e)}, status=500)
