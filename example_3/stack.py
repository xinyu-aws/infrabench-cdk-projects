from constructs import Construct
from aws_cdk import custom_resources as cr
from aws_cdk import aws_iam as iam
from aws_cdk import aws_connect as connect


class ContactFlow(Construct):

    def __init__(self, scope: Construct, construct_id: str,instance_arn, cf_name, cf_type, cf_content,cf_description,  **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)

        # https://docs.aws.amazon.com/cdk/api/v2/python/aws_cdk.aws_connect/CfnContactFlow.html
        self.resource = connect.CfnContactFlow(self, "CF",
            content=cf_content,
            instance_arn=instance_arn,
            name=cf_name,
            type=cf_type,
            # the properties below are optional
            description= cf_description,
            state="ACTIVE",
        )


class ConnectQueues(Construct):
    def __init__(self, scope: Construct, id: str) -> None:
        super().__init__(scope, id)

        queue_list = cr.AwsCustomResource(
            self,
            "ListQueues",
            on_create=cr.AwsSdkCall(
                service="connect",
                action="listQueues",
                parameters={
                    "InstanceId": "test-instance-id",
                    "MaxResults": 1
                },
                physical_resource_id=cr.PhysicalResourceId.of("QueueList"),
                output_paths=["QueueSummaryList"]
            ),
            policy=cr.AwsCustomResourcePolicy.from_statements([
                iam.PolicyStatement(
                    actions=["connect:ListQueues"],
                    resources=["*"],
                )
            ]),
            install_latest_aws_sdk=True
        )

        
        # Get the first queue from the list
        self.first_queue = queue_list.get_response_field("QueueSummaryList.0.Id")
        self.queues = queue_list.get_response_field("QueueSummaryList")
