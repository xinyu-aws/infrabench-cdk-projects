import aws_cdk as cdk
from aws_cdk.assertions import Template, Match
import pytest
from ddb_zero_etl.ddb_to_aoss_zero_etl_stack import DdbToAossZeroEtlStack

@pytest.fixture
def app():
    return cdk.App()

@pytest.fixture
def stack(app):
    return DdbToAossZeroEtlStack(app, "TestStack")

@pytest.fixture
def template(stack):
    template_obj = Template.from_stack(stack)
    
    return template_obj


def test_log_group_created(template):
    # Test if the CloudWatch log group is created
    template.has_resource_properties("AWS::Logs::LogGroup", {
        "LogGroupName": Match.string_like_regexp(r"/aws/vendedlogs/OpenSearchIngestion/ddb-to-aoss-\d+-pipe/audit-logs"),
        "RetentionInDays": 3
    })

def test_opensearch_ingestion_pipeline_created(template):
    # Test if the OpenSearch Ingestion pipeline is created
    template.resource_count_is("AWS::OSIS::Pipeline", 1)

def test_pipeline_properties(template):
    # Test if the pipeline has the correct properties
    template.has_resource_properties("AWS::OSIS::Pipeline", {
        "PipelineName": Match.string_like_regexp(r"ddb-to-aoss-\d+-pipe"),
        "MinUnits": 1,
        "MaxUnits": 4,
        "LogPublishingOptions": {
            "IsLoggingEnabled": True,
            "CloudWatchLogDestination": {
                "LogGroup": Match.string_like_regexp(r"/aws/vendedlogs/OpenSearchIngestion/ddb-to-aoss-\d+-pipe/audit-logs")
            }
        }
    })


def test_pipeline_dependencies(template):
    # Test if the pipeline depends on the OpenSearch Serverless collection
    template.has_resource("AWS::OSIS::Pipeline", {
        "DependsOn": Match.array_with([
            Match.string_like_regexp(r".*Collection.*")
        ])
    })
