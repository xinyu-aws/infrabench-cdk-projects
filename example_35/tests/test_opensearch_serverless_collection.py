import aws_cdk as cdk
from aws_cdk.assertions import Template, Match
import pytest
from ctcwl_oss.ctcwl_oss_stack import CtcwlOssStack

@pytest.fixture
def app():
    return cdk.App()

@pytest.fixture
def stack(app):
    return CtcwlOssStack(app, "TestStack")

@pytest.fixture
def template(stack):
    return Template.from_stack(stack)

def test_network_policy_created(template):
    template.has_resource_properties("AWS::OpenSearchServerless::SecurityPolicy", {
        "Name": "svlctcwlnetwork",
        "Type": "network",
        "Description": Match.string_like_regexp(".*ctcollection.*")
    })

def test_encryption_policy_created(template):
    template.has_resource_properties("AWS::OpenSearchServerless::SecurityPolicy", {
        "Name": "svlctcwlencryption",
        "Type": "encryption",
        "Description": Match.string_like_regexp(".*ctcollection.*")
    })

def test_collection_created(template):
    template.has_resource_properties("AWS::OpenSearchServerless::Collection", {
        "Name": "ctcollection",
        "Type": "TIMESERIES"
    })

def test_data_access_policy_created(template):
    template.has_resource_properties("AWS::OpenSearchServerless::AccessPolicy", {
        "Name": "svlctcwldata",
        "Type": "data",
        "Description": Match.string_like_regexp(".*ctcollection.*")
    })

def test_collection_dependencies(template):
    template.has_resource("AWS::OpenSearchServerless::Collection", {
        "DependsOn": Match.array_with(["SvlCTCWLEncryption"])
    })
