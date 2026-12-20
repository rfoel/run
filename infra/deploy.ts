/// <reference path="../.sst/platform/config.d.ts" />

// The Deploy workflow (.github/workflows/deploy.yml) deploys production with
// this role on every push to main. SST creates and changes every kind of
// resource (IAM roles included), so it holds AdministratorAccess; the trust is
// what guards it: only jobs in this repository's "production" environment.
// GitHub's OIDC provider already exists in the account, so it is looked up.
export const deployRole =
  $app.stage === "production" ? createDeployRole() : undefined;

function createDeployRole() {
  const github = aws.iam.getOpenIdConnectProviderOutput({
    url: "https://token.actions.githubusercontent.com",
  });
  const role = new aws.iam.Role("DeployRole", {
    description:
      "run production deploys (GitHub Actions, rfoel/run, production environment)",
    maxSessionDuration: 3600,
    assumeRolePolicy: github.arn.apply((arn) =>
      JSON.stringify({
        Version: "2012-10-17",
        Statement: [
          {
            Effect: "Allow",
            Principal: { Federated: arn },
            Action: "sts:AssumeRoleWithWebIdentity",
            Condition: {
              StringEquals: {
                "token.actions.githubusercontent.com:aud": "sts.amazonaws.com",
                // GitHub's immutable subject (owner and repository with their
                // numeric ids); with an environment, the subject carries the
                // environment instead of the branch.
                "token.actions.githubusercontent.com:sub":
                  "repo:rfoel@19496473/run@1238139073:environment:production",
              },
            },
          },
        ],
      }),
    ),
  });
  new aws.iam.RolePolicyAttachment("DeployAdmin", {
    role: role.name,
    policyArn: "arn:aws:iam::aws:policy/AdministratorAccess",
  });
  return role;
}
