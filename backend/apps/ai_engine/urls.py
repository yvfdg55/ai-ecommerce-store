from django.urls import path

from .views import (
    AssistantView,
    CustomerRFMView,
    DecisionLogListView,
    DraftListCreateView,
    DraftReviewView,
    FraudSignalView,
    InventoryForecastView,
    KillSwitchListView,
    KillSwitchUpdateView,
    ProductSentimentView,
    RecommendationsView,
    SalesForecastView,
    SemanticSearchView,
    SentimentView,
)

urlpatterns = [
    # مستوى 0 — قراءة عامة مقيدة بالمعدل
    path("recommendations/", RecommendationsView.as_view(), name="ai-recommendations"),
    path("search/", SemanticSearchView.as_view(), name="ai-search"),
    path("assistant/", AssistantView.as_view(), name="ai-assistant"),
    # تحليلات وتنبؤات للموظفين المختصين
    path("sentiment/", SentimentView.as_view(), name="ai-sentiment"),
    path("sentiment/products/<int:product_id>/", ProductSentimentView.as_view(), name="ai-sentiment-product"),
    path("customers/<int:user_id>/rfm/", CustomerRFMView.as_view(), name="ai-customer-rfm"),
    path("forecast/sales/", SalesForecastView.as_view(), name="ai-forecast-sales"),
    path("forecast/inventory/", InventoryForecastView.as_view(), name="ai-forecast-inventory"),
    path("fraud/users/<int:user_id>/signal/", FraudSignalView.as_view(), name="ai-fraud-signal"),
    # مستوى 1 — مسودات بانتظار اعتماد بشري
    path("drafts/", DraftListCreateView.as_view(), name="ai-drafts"),
    path("drafts/<int:draft_id>/review/", DraftReviewView.as_view(), name="ai-draft-review"),
    # حوكمة — مدير النظام والمالي فقط
    path("decisions/", DecisionLogListView.as_view(), name="ai-decisions"),
    path("kill-switch/", KillSwitchListView.as_view(), name="ai-kill-switch-list"),
    path("kill-switch/update/", KillSwitchUpdateView.as_view(), name="ai-kill-switch-update"),
]
