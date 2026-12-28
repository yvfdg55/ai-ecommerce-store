"""عروض محرك الذكاء الاصطناعي — قراءة/اقتراح فقط، بحدود معدل AI، وسقوط آمن.

لا مسار هنا ينفّذ دفعًا أو يعدّل سعرًا أو مخزونًا أو طلبًا (SEC-AI-03/09).
المستوى 1 (مسودات) يُنشأ ويُراجع بشريًا فقط؛ الحوكمة لمدير النظام حصرًا.
"""

from __future__ import annotations

from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.authentication import TokenAuthentication
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.core.permissions import (
    ROLE_ADMIN,
    ROLE_FINANCE,
    ROLE_INVENTORY,
    ROLE_PRODUCT,
    ROLE_SUPPORT,
    HasRole,
)

from .models import AIDecisionLog, AIDraft, AIKillSwitch
from .serializers import (
    AssistantQuestionSerializer,
    DecisionLogSerializer,
    DraftCreateSerializer,
    DraftReviewSerializer,
    DraftSerializer,
    KillSwitchSerializer,
    KillSwitchUpdateSerializer,
    RecommendationQuerySerializer,
    SearchQuerySerializer,
)
from .services import (
    analyze_sentiment,
    assistant_answer,
    create_draft,
    customer_rfm_segment,
    forecast_inventory,
    forecast_sales,
    fraud_signal,
    get_recommendations,
    product_sentiment_summary,
    review_draft,
    semantic_search,
    set_kill_switch,
)


class _AIThrottleMixin:
    throttle_scope = "ai"
    throttle_classes = [ScopedRateThrottle]


class RecommendationsView(_AIThrottleMixin, APIView):
    permission_classes = [AllowAny]
    authentication_classes = [TokenAuthentication]

    def get(self, request):
        serializer = RecommendationQuerySerializer(data=request.query_params)
        serializer.is_valid(raise_exception=True)
        user = request.user if request.user.is_authenticated else None
        result = get_recommendations(user=user, **serializer.validated_data)
        return Response(result)


class SemanticSearchView(_AIThrottleMixin, APIView):
    permission_classes = [AllowAny]
    authentication_classes = [TokenAuthentication]

    def get(self, request):
        serializer = SearchQuerySerializer(data=request.query_params)
        serializer.is_valid(raise_exception=True)
        result = semantic_search(query=serializer.validated_data["q"], limit=serializer.validated_data["limit"])
        return Response(result)


class AssistantView(_AIThrottleMixin, APIView):
    permission_classes = [AllowAny]
    authentication_classes = [TokenAuthentication]

    def post(self, request):
        serializer = AssistantQuestionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = request.user if request.user.is_authenticated else None
        result = assistant_answer(user=user, question=serializer.validated_data["question"])
        return Response(result)


class SentimentView(_AIThrottleMixin, APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [HasRole]
    required_roles = [ROLE_SUPPORT, ROLE_PRODUCT, ROLE_ADMIN]

    def post(self, request):
        text = (request.data or {}).get("text", "")
        return Response(analyze_sentiment(text=str(text)[:5000]))


class ProductSentimentView(_AIThrottleMixin, APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [HasRole]
    required_roles = [ROLE_SUPPORT, ROLE_PRODUCT, ROLE_ADMIN]

    def get(self, request, product_id):
        return Response(product_sentiment_summary(product_id=product_id))


class CustomerRFMView(_AIThrottleMixin, APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [HasRole]
    required_roles = [ROLE_FINANCE, ROLE_SUPPORT, ROLE_ADMIN]

    def get(self, request, user_id):
        return Response(customer_rfm_segment(user_id=user_id))


class SalesForecastView(_AIThrottleMixin, APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [HasRole]
    required_roles = [ROLE_FINANCE, ROLE_ADMIN, ROLE_INVENTORY]

    def get(self, request):
        try:
            days = int(request.query_params.get("days", "7"))
        except (TypeError, ValueError):
            days = 7
        return Response(forecast_sales(days_ahead=days))


class InventoryForecastView(_AIThrottleMixin, APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [HasRole]
    required_roles = [ROLE_INVENTORY, ROLE_ADMIN]

    def get(self, request):
        try:
            horizon = int(request.query_params.get("horizon", "14"))
        except (TypeError, ValueError):
            horizon = 14
        return Response({"items": forecast_inventory(horizon_days=horizon), "task": "forecast_inventory"})


class FraudSignalView(_AIThrottleMixin, APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [HasRole]
    required_roles = [ROLE_FINANCE, ROLE_ADMIN]

    def get(self, request, user_id):
        return Response(fraud_signal(user_id=user_id))


class DraftListCreateView(_AIThrottleMixin, APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [HasRole]
    required_roles = [ROLE_PRODUCT, ROLE_SUPPORT, ROLE_ADMIN]

    def get(self, request):
        return Response(DraftSerializer(AIDraft.objects.all()[:100], many=True).data)

    def post(self, request):
        serializer = DraftCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        draft = create_draft(actor=request.user, **serializer.validated_data)
        return Response(DraftSerializer(draft).data, status=status.HTTP_201_CREATED)


class DraftReviewView(_AIThrottleMixin, APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [HasRole]
    required_roles = [ROLE_PRODUCT, ROLE_SUPPORT, ROLE_ADMIN]

    def post(self, request, draft_id):
        serializer = DraftReviewSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        draft = get_object_or_404(AIDraft, pk=draft_id)
        draft = review_draft(draft=draft, reviewer=request.user, **serializer.validated_data)
        return Response(DraftSerializer(draft).data)


class DecisionLogListView(_AIThrottleMixin, APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [HasRole]
    required_roles = [ROLE_ADMIN, ROLE_FINANCE]

    def get(self, request):
        qs = AIDecisionLog.objects.all()
        task = request.query_params.get("task", "")
        if task:
            qs = qs.filter(task_type=task)
        return Response(DecisionLogSerializer(qs[:200], many=True).data)


class KillSwitchListView(_AIThrottleMixin, APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [HasRole]
    required_roles = [ROLE_ADMIN]

    def get(self, request):
        return Response(KillSwitchSerializer(AIKillSwitch.objects.all(), many=True).data)


class KillSwitchUpdateView(_AIThrottleMixin, APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [HasRole]
    required_roles = [ROLE_ADMIN]

    def post(self, request):
        serializer = KillSwitchUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        switch = set_kill_switch(actor=request.user, **serializer.validated_data)
        return Response(KillSwitchSerializer(switch).data)
