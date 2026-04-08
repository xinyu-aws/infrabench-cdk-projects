from aws_cdk import (
    Duration,
    RemovalPolicy,
    Stack,
    aws_iam as iam,
    aws_s3 as s3,
    CfnOutput,
    aws_lambda,
    aws_sns_subscriptions as subs,
    aws_sns as sns,
    aws_dynamodb as ddb,
)
from constructs import Construct


REMOVAL_POLICY = RemovalPolicy.RETAIN
TABLE_CONFIG = dict (removal_policy=REMOVAL_POLICY, billing_mode= ddb.BillingMode.PAY_PER_REQUEST)
AGENT_ID = None  # Set via cdk.json or --context agent_id=...
AGENT_ALIAS_ID = None  # Set via cdk.json or --context agent_alias_id=...
LAMBDA_TIMEOUT = 900

BASE_LAMBDA_CONFIG = dict(
    timeout=Duration.seconds(LAMBDA_TIMEOUT),
    memory_size=512,
    
    runtime=aws_lambda.Runtime.PYTHON_3_13,
    architecture=aws_lambda.Architecture.ARM_64,
    tracing=aws_lambda.Tracing.ACTIVE,
)

class Tables(Construct):

    def __init__(self, scope: Construct, construct_id: str, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)

        self.messages = ddb.Table(
            self, "Messages",partition_key=ddb.Attribute(name="id", type=ddb.AttributeType.STRING),
            **TABLE_CONFIG)

class Topic(Construct):

    def __init__(
        self, scope: Construct, construct_id: str, notification_email=None, lambda_function=None, **kwargs
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)

        self.topic = sns.Topic(self, "Topic")

        if lambda_function:
            self.topic.add_subscription(subs.LambdaSubscription(lambda_function))


    def add_lambda_subscription(self, lambda_function):
        self.topic.add_subscription(subs.LambdaSubscription(lambda_function))

    

class Lambdas(Construct):
    def __init__(
        self, scope: Construct, construct_id: str, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)

        # ======================================================================
        # Lambda Envia la notificación al topoc
        # ======================================================================
        self.whatsapp_event_handler = aws_lambda.Function(
            self,
            "WABAEventHandler",
            code=aws_lambda.Code.from_asset("./lambdas/"),
            handler="lambda_function.lambda_handler",
            **BASE_LAMBDA_CONFIG,
        )


class EndUserMessagingBedrockStack(Stack):

    def __init__(self, scope: Construct, construct_id: str, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)

        stk = Stack.of(self)

        Fn = Lambdas(self, "L")

        Tp = Topic(self, "WhatsappEventsDestination", lambda_function=Fn.whatsapp_event_handler)
        Tb = Tables(self, "T")
        Tb.messages.grant_read_write_data(Fn.whatsapp_event_handler)

        B = s3.Bucket(self, "S3", removal_policy=RemovalPolicy.DESTROY)
        B.grant_read_write(Fn.whatsapp_event_handler)
        

        Fn.whatsapp_event_handler.add_environment("TABLE_NAME", Tb.messages.table_name)
        agent_id = self.node.try_get_context("agent_id") or "YOURAGENTID"
        agent_alias_id = self.node.try_get_context("agent_alias_id") or "TSTALIASID"
        Fn.whatsapp_event_handler.add_environment("AGENT_ID", agent_id)
        Fn.whatsapp_event_handler.add_environment("AGENT_ALIAS_ID", agent_alias_id)
        Fn.whatsapp_event_handler.add_environment("BUCKET_NAME", B.bucket_name)
        Fn.whatsapp_event_handler.add_environment("VOICE_PREFIX", "voice_")

        Tp.topic.add_to_resource_policy(
            iam.PolicyStatement(
                effect=iam.Effect.ALLOW,
                principals=[iam.ServicePrincipal("social-messaging.amazonaws.com")],
                actions=["sns:Publish"],
                resources=[Tp.topic.topic_arn]
            )
        )

        Fn.whatsapp_event_handler.add_to_role_policy(
            iam.PolicyStatement(
                actions=["social-messaging:SendWhatsAppMessage", "social-messaging:GetWhatsAppMessageMedia"],
                resources=[f"arn:aws:social-messaging:*:*:phone-number-id/*"]
            )
        )
        Fn.whatsapp_event_handler.add_to_role_policy(
            iam.PolicyStatement(
                actions=["transcribe:*", ],
                resources=["*"]
            )
        )
        Fn.whatsapp_event_handler.add_to_role_policy(
            iam.PolicyStatement(
                actions=["bedrock:Invoke*"],
                resources=[
                    "arn:aws:bedrock:us-west-2::agent*",
                    "arn:aws:bedrock:us-west-2::foundation-model/*",
                    "arn:aws:bedrock:us-west-2::inference-profile/*",
                ]
            )
        )

        CfnOutput(self, "TopicArn", value=Tp.topic.topic_arn)
