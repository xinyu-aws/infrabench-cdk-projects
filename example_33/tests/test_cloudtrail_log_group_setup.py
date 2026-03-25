import aws_cdk as cdk
from aws_cdk.assertions import Template, Match
import pytest
from ctcwl_oss.ctcwl_oss_stack import CtcwlOssStack
import json

@pytest.fixture
def app():
    return cdk.App()

@pytest.fixture
def stack(app):
    return CtcwlOssStack(app, "TestStack")

@pytest.fixture
def template(stack):
    template_obj = Template.from_stack(stack)
    template_dict = template_obj.to_json()
    return template_obj

def test_cloudwatch_log_group_created(template):
    template.has_resource_properties("AWS::Logs::LogGroup", {
        "LogGroupName": "SvlCTCWL/svl_cloudtrail_logs",
        "RetentionInDays": 3
    })

def test_cloudtrail_created(template):
    template.has_resource_properties("AWS::CloudTrail::Trail", {
        "IsLogging": True,
        "CloudWatchLogsLogGroupArn": Match.any_value()
    })

def test_subscription_filter_created(template):
    template.has_resource_properties("AWS::Logs::SubscriptionFilter", {
        "LogGroupName": Match.any_value(),
        "FilterPattern": "",
        "DestinationArn": Match.any_value()
    })

def test_log_group_removal_policy(template):
    template.has_resource("AWS::Logs::LogGroup", {
        "DeletionPolicy": "Delete"
    })

def test_cloudtrail_log_group_association(template):
    template.has_resource("AWS::CloudTrail::Trail", {
        "Properties": {
            "CloudWatchLogsLogGroupArn": {
                "Fn::GetAtt": Match.array_with([
                    Match.string_like_regexp("SvlCTCWLLogGroup.*"),  # Use regex to match any suffix
                    "Arn"
                ])
            }
        }
    })
