#!/usr/bin/env python3

import aws_cdk as cdk

from infra.lambda_redshift_ddl_stack import RedshiftDdlStack

app = cdk.App()
vpc_stack = RedshiftDdlStack(app, "RedshiftDdlStack")
app.synth()
