"""TODO 6: as protecoes de custo (confere o template do CloudFormation)."""


def test_api_com_limite_de_taxa(sintetizar):
    t = sintetizar()
    t.resource_count_is("AWS::ApiGatewayV2::Stage", 1)
    t.has_resource_properties("AWS::ApiGatewayV2::Stage", {
        "StageName": "$default",
        "AutoDeploy": True,
        "DefaultRouteSettings": {"ThrottlingRateLimit": 2, "ThrottlingBurstLimit": 5},
    })


def test_orcamento_com_alerta(sintetizar):
    t = sintetizar(email_alerta="estudo@exemplo.com", limite_dolares=2)
    t.has_resource_properties("AWS::Budgets::Budget", {
        "Budget": {"BudgetType": "COST", "TimeUnit": "MONTHLY", "BudgetLimit": {"Amount": 2, "Unit": "USD"}},
        "NotificationsWithSubscribers": [{
            "Notification": {"NotificationType": "ACTUAL", "ComparisonOperator": "GREATER_THAN",
                             "Threshold": 80, "ThresholdType": "PERCENTAGE"},
            "Subscribers": [{"SubscriptionType": "EMAIL", "Address": "estudo@exemplo.com"}],
        }],
    })


def test_sem_email_sem_orcamento(sintetizar):
    sintetizar().resource_count_is("AWS::Budgets::Budget", 0)
