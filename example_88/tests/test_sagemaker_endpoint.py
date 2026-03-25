import aws_cdk as cdk
import pytest
from aws_cdk.assertions import Match, Template
from sagemaker_multimodel_endpoint.sagemaker_multimodel_endpoint_stack import (
    SagemakerMultimodelEndpointStack,
)


@pytest.fixture
def app():
    return cdk.App()


@pytest.fixture
def stack(app):
    return SagemakerMultimodelEndpointStack(app, "TestStack")


@pytest.fixture
def template(stack):
    return Template.from_stack(stack)


def test_dependencies(template):
    # verify that all the resources exist
    template.resource_count_is("AWS::SageMaker::Model", 1)
    template.resource_count_is("AWS::SageMaker::EndpointConfig", 1)
    template.resource_count_is("AWS::SageMaker::Endpoint", 1)


def test_endpoint_config_created(template):
    # Test that the endpoint config is created with the correct name
    template.has_resource_properties(
        "AWS::SageMaker::EndpointConfig", {"EndpointConfigName": "MultiModel"}
    )


def test_endpoint_config_production_variants(template):
    # Test that the production variants are configured correctly
    template.has_resource_properties(
        "AWS::SageMaker::EndpointConfig",
        {
            "ProductionVariants": Match.array_with(
                [
                    Match.object_like(
                        {
                            "InstanceType": "ml.m5.xlarge",
                            "InitialInstanceCount": 2,
                            "VariantName": "all",
                        }
                    )
                ]
            )
        },
    )


def test_endpoint_created(template):
    # Test that the endpoint is created with the correct name
    template.has_resource_properties(
        "AWS::SageMaker::Endpoint", {"EndpointName": "MultiModelEndpoint"}
    )


def test_endpoint_config_reference(template):
    # Test that the endpoint references the endpoint config
    template.has_resource_properties(
        "AWS::SageMaker::Endpoint", {"EndpointConfigName": Match.any_value()}
    )
