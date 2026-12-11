#!/usr/bin/env python3
"""Demo API for the Strands Box POC: CloudFront -> HTTP API -> Lambda (async worker) -> AgentCore Runtime."""
import aws_cdk as cdk
from aws_cdk import (
    Duration, RemovalPolicy, Stack,
    aws_apigatewayv2 as apigw,
    aws_apigatewayv2_integrations as integ,
    aws_cloudfront as cf,
    aws_cloudfront_origins as origins,
    aws_dynamodb as ddb,
    aws_iam as iam,
    aws_lambda as lambda_,
    aws_logs as logs,
    aws_secretsmanager as sm,
)
from constructs import Construct


class BoxDemoApiStack(Stack):
    def __init__(self, scope: Construct, cid: str, *, runtime_arn: str, runtime_id: str, **kw) -> None:
        super().__init__(scope, cid, **kw)

        table = ddb.Table(self, "Jobs", partition_key=ddb.Attribute(name="jobId", type=ddb.AttributeType.STRING),
                          billing_mode=ddb.BillingMode.PAY_PER_REQUEST, time_to_live_attribute="ttl",
                          removal_policy=RemovalPolicy.DESTROY)

        origin_secret = sm.Secret(self, "OriginSecret", description="CloudFront -> API origin header",
                                  generate_secret_string=sm.SecretStringGenerator(exclude_punctuation=True, password_length=40))
        demo_key = sm.Secret(self, "DemoKey", description="Presenter passcode for free-form prompts",
                             generate_secret_string=sm.SecretStringGenerator(exclude_punctuation=True, password_length=12))

        log_group = f"/aws/bedrock-agentcore/runtimes/{runtime_id}-DEFAULT"
        fn = lambda_.Function(
            self, "DemoApiFn",
            runtime=lambda_.Runtime.PYTHON_3_12,
            handler="handler.handler",
            code=lambda_.Code.from_asset("lambda"),
            timeout=Duration.seconds(600),
            memory_size=512,
            reserved_concurrent_executions=5,
            log_retention=logs.RetentionDays.ONE_WEEK,
            environment={
                "RUNTIME_ARN": runtime_arn,
                "TABLE_NAME": table.table_name,
                "RUNTIME_LOG_GROUP": log_group,
                "ORIGIN_SECRET_ARN": origin_secret.secret_arn,
                "DEMO_KEY_SECRET_ARN": demo_key.secret_arn,
            },
        )
        # One click = one agent run: no async retries.
        fn.configure_async_invoke(retry_attempts=0, max_event_age=Duration.minutes(10))
        table.grant_read_write_data(fn)
        origin_secret.grant_read(fn)
        demo_key.grant_read(fn)
        fn.add_to_role_policy(iam.PolicyStatement(
            actions=["bedrock-agentcore:InvokeAgentRuntime"],
            resources=[runtime_arn, f"{runtime_arn}/*"]))
        fn.add_to_role_policy(iam.PolicyStatement(
            actions=["logs:FilterLogEvents"],
            resources=[f"arn:aws:logs:{self.region}:{self.account}:log-group:{log_group}:*"]))
        # Self-invoke for the async worker (ARN built by name to avoid a circular reference).
        fn.add_to_role_policy(iam.PolicyStatement(
            actions=["lambda:InvokeFunction"],
            resources=[f"arn:aws:lambda:{self.region}:{self.account}:function:StrandsBoxDemoApi-DemoApiFn*"]))

        api = apigw.HttpApi(
            self, "Api",
            cors_preflight=apigw.CorsPreflightOptions(
                allow_origins=["https://cdn.chrisai.blog", "http://localhost:8799"],
                allow_methods=[apigw.CorsHttpMethod.GET, apigw.CorsHttpMethod.POST, apigw.CorsHttpMethod.OPTIONS],
                allow_headers=["content-type", "x-demo-key"], max_age=Duration.hours(1)),
        )
        li = integ.HttpLambdaIntegration("Li", fn)
        api.add_routes(path="/api/{proxy+}", methods=[apigw.HttpMethod.GET, apigw.HttpMethod.POST], integration=li)
        stage = api.default_stage.node.default_child
        stage.default_route_settings = apigw.CfnStage.RouteSettingsProperty(
            throttling_burst_limit=10, throttling_rate_limit=5)

        dist = cf.Distribution(
            self, "ApiDist",
            comment="Strands Box POC demo API",
            default_behavior=cf.BehaviorOptions(
                origin=origins.HttpOrigin(
                    f"{api.api_id}.execute-api.{self.region}.amazonaws.com",
                    custom_headers={"x-origin-secret": origin_secret.secret_value.unsafe_unwrap()}),
                viewer_protocol_policy=cf.ViewerProtocolPolicy.HTTPS_ONLY,
                allowed_methods=cf.AllowedMethods.ALLOW_ALL,
                cache_policy=cf.CachePolicy.CACHING_DISABLED,
                origin_request_policy=cf.OriginRequestPolicy.ALL_VIEWER_EXCEPT_HOST_HEADER,
            ),
            price_class=cf.PriceClass.PRICE_CLASS_100,
        )
        cdk.CfnOutput(self, "ApiUrl", value=f"https://{dist.distribution_domain_name}")
        cdk.CfnOutput(self, "DemoKeySecretArn", value=demo_key.secret_arn)
        cdk.CfnOutput(self, "TableName", value=table.table_name)


app = cdk.App()
BoxDemoApiStack(
    app, "StrandsBoxDemoApi",
    runtime_arn=app.node.try_get_context("runtime_arn") or "arn:aws:bedrock-agentcore:us-west-2:000000000000:runtime/placeholder",
    runtime_id=app.node.try_get_context("runtime_id") or "placeholder",
    env=cdk.Environment(region="us-west-2"),
)
app.synth()
