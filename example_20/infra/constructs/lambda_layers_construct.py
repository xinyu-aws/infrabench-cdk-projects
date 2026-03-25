"""
Copyright 2023 Amazon.com, Inc. or its affiliates. All Rights Reserved.

This is AWS Content subject to the terms of the Customer Agreement
----------------------------------------------------------------------
File content:
    Layers constructs
"""

import os
from pathlib import Path

from aws_cdk import Aws, BundlingOptions, BundlingOutput, DockerImage, RemovalPolicy
from aws_cdk import aws_lambda as _lambda
from aws_cdk.aws_s3_assets import Asset
from constructs import Construct

AWS_LAMBDA_POWERTOOL_LAYER_VERSION_ARN = "arn:aws:lambda:{region}:017000801446:layer:AWSLambdaPowertoolsPythonV2:45"

class LambdaLayers(Construct):
    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        **kwargs,
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)

        self._architecture = _lambda.Architecture.X86_64
        self._build_image_version = "latest"
        self._runtime = _lambda.Runtime.PYTHON_3_13

        # AWS Lambda PowerTools
        self.aws_lambda_powertools_layer = _lambda.LayerVersion.from_layer_version_arn(
            self,
            f"{construct_id}-lambda-powertools-layer",
            layer_version_arn=AWS_LAMBDA_POWERTOOL_LAYER_VERSION_ARN.format(region=Aws.REGION),
        )

        #  Source data processing layer
        root_path = Path(__file__).parent.parent.parent
        self.source_data_processing_layer = self._create_layer_from_asset(
            layer_name=f"{construct_id}-source-data-processing-layer",
            path_to_layer_assets=os.path.join(root_path, "assets/lambda/layers/source_data_processing"),
            description="Lambda layer that contains libraries for source data processing from s3 files",
        )

        # Add psycopg2 layer
        self.psycopg2_layer = self._create_layer_from_asset(
            layer_name=f"{construct_id}-psycopg2-layer",
            path_to_layer_assets=os.path.join(root_path, "assets/lambda/layers/psycopg2"),
            description="Lambda layer that contains psycopg2 library", binary=True
        )

        # sqlparse layer
        self.sqlparse_layer = self._create_layer_from_asset(
            layer_name=f"{construct_id}-sqlparse-layer",
            path_to_layer_assets=os.path.join(root_path, "assets/lambda/layers/sqlparse"),
            description="Lambda layer that contains sqlparse library"
        )

        # aws requests layer
        self.requests_layer = self._create_layer_from_asset(
            layer_name=f"{construct_id}-requests-layer",
            path_to_layer_assets=os.path.join(root_path, "assets/lambda/layers/requests"),
            description="Lambda layer that contains aws requests library for oss"
        )

        # aws requests layer
        self.boto3_layer = self._create_layer_from_asset(
            layer_name=f"{construct_id}-boto3-layer",
            path_to_layer_assets=os.path.join(root_path, "assets/lambda/layers/boto3"),
            description="Lambda layer that contains latest boto3 version"
        )

    def _create_layer_from_asset(
        self, layer_name: str, path_to_layer_assets: str, description: str, binary=False
    ) -> _lambda.LayerVersion:
        """Create a layer from an S3 asset

        This is a valid option if the layer only requires to install Python packages on top of base Lambda Python images

        Parameters
        ----------
        layer_name : str
            Name of the layer
        path_to_layer_assets : str
            full path to the disk location of the asset that contains a `requirements.txt` file and, `*.whl` files if needed
        description : str
            describe what the purpose of the layer

        Returns
        -------
        _lambda.LayerVersion
            Lambda layer
        """
        ecr = self._runtime.bundling_image.image + f":{self._build_image_version}-{self._architecture.to_string()}"
        pip_command = "pip --no-cache-dir install -r requirements.txt -t /asset-output/python"
        if binary:
            pip_command += " --only-binary=:all:"
        bundling_option = BundlingOptions(
            image=DockerImage(ecr),
            command=[
                "bash",
                "-c",
                pip_command,
            ],
            output_type=BundlingOutput.AUTO_DISCOVER,
            platform=self._architecture.docker_platform,
            network="host",
        )
        layer_asset = Asset(self, f"{layer_name}-BundledAsset", path=path_to_layer_assets, bundling=bundling_option)

        return _lambda.LayerVersion(
            self,
            layer_name,
            code=_lambda.Code.from_bucket(layer_asset.bucket, layer_asset.s3_object_key),
            compatible_runtimes=[self._runtime],
            compatible_architectures=[self._architecture],
            removal_policy=RemovalPolicy.DESTROY,
            layer_version_name=layer_name,
            description=description,
        )
