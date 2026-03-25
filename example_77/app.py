#!/usr/bin/env python3
import os

import aws_cdk as cdk

from infra.stack import ApplicationStack


app = cdk.App()
ApplicationStack(app, "app")

app.synth()
