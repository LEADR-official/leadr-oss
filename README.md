# LEADR - Cross-platform Leaderboards for Game Devs

![GitHub Tag](https://img.shields.io/github/v/tag/LEADR-Official/leadr-oss?color=FF007A)
![GitHub commit activity](https://img.shields.io/github/commit-activity/m/LEADR-Official/leadr-oss)
[![Tests Passing](https://github.com/LEADR-official/leadr-oss/actions/workflows/ci.yaml/badge.svg)](https://github.com/LEADR-official/leadr-oss/actions/workflows/ci.yaml)
[![License](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](https://opensource.org/licenses/Apache-2.0)

**Cross-platform leaderboards for game developers**. Add feature-rich leaderboards to your game on any platform, any engine, and unify all your players in one place. Open-source, with built-in anti-cheat and more, without trying to be your entire backend.

> **New to LEADR?** Follow the [Quick Start guide](https://docs.leadr.gg/latest/quick-start/)
> to create your account and set up your first leaderboard.

## Game Features

- **Cross Platform** - No need to individually integrate Steam Workshop, Unity Cloud, Google Play Services...
- **Developer Friendly** - The best docs. The clearest SDKs. Actual interest in the community
- **Anti-cheat by Default** - Secure and sophisticated server implementation to minimise and help triage abuse
- **We Do Leaderboards** - Different modes, levels, difficulties, geographies, units, sorting and more
- **Seasons & Temporary Boards** - Automated leaderboards that reset or disable based on date & time
- **More Than Just Scores** - Store replay data, share live-updating web pages, track player progress and more

## Software Features

- **Open-Source Core** - LEADR's cloud service is built on this very same open-source core
- **Fully documented** - Clear, complete, developer-friendly docs
- **Docker Ready** - Deploy to any cloud platform in minutes
- **Secure & Scalable** - Built to the latest industry standards by expert backend software developers (sadly we're better at making web apps than games)

> [!TIP]
> Don't want the hassle of deploying it yourself? Get started for free at [https://docs.leadr.gg/latest/quick-start](https://docs.leadr.gg/latest/quick-start)

## LEADR Cloud Features

- **Free Tier Available** - Start in seconds at no cost, only pay when you need studio-grade features
- **Scales With Your Audience** - LEADR's infrastructure is ready for your game to go viral
- **Beautiful Web Views** - Make your leaderboards visible, with auto-generated, shareable, modern pages
- **More coming soon** - LEADR is under active development and [we've got lots planned](https://docs.leadr.gg/latest/roadmap/)...

## Quick Start

### LEADR Cloud

Follow the [Quick Start guide](https://docs.leadr.gg/latest/quick-start/) to create your account and first leaderboard.

Think docs are overated? Download LEADR app and forge your own path:

**Windows:** [Download the LEADR App](https://leadr.gg/download/windows)

**macOS / Linux:**

```bash
curl -sSL https://leadr.gg/download/install.sh | bash
```

### Self-host

Deploy our prebuilt & production-ready image to your preferred cloud host:

```plaintext
ghcr.io/LEADR-official/leadr-oss:latest
```

See the [self-hosting docs](https://docs.leadr.gg/latest/api/self_host/) for configuration and deployment guides.

## What's Next

- **[Quick Start](https://docs.leadr.gg/latest/quick-start/)** - Create your account and first leaderboard
- **[SDKs](https://docs.leadr.gg/latest/sdks/)** - Integrate LEADR into your game (Godot, Unity, REST API)
- **[Join the Community!](https://discord.gg/RMUukcAxSZ){"target"="\_blank"}** - Get support and inspiration on the LEADR Discord
- **[Full Documentation](https://docs.leadr.gg/latest/features)** - Explore all features

______________________________________________________________________

## Developer Documentation

### Generating a Superadmin API Key

LEADR requires a `SUPERADMIN_API_KEY` to bootstrap the first admin user. Generate one with:

```bash
echo "ldr_$(openssl rand -base64 60 | tr -d '/+=\n')"
```

The key must be `ldr_` followed by 64-128 letters and digits, which the command above produces. The server refuses to start otherwise.

Set the output as `SUPERADMIN_API_KEY` in your `.env` file before starting the server.

### Local Development

...

### Docker Build

```bash
# Build image
docker buildx build -t leadr-api --load .

# Run locally (generate SUPERADMIN_API_KEY with the command above)
docker run -p 3000:3000 \
  -e SUPERADMIN_API_KEY="$SUPERADMIN_API_KEY" \
  leadr-api
```

### Database Management

LEADR uses PostgreSQL and supports both local development databases and managed PostgreSQL services (LEADR Cloud uses [Neon](https://neon.tech).

#### Using External PostgreSQL (Recommended for Production)

When using Neon's managed PostgreSQL, configure two endpoints:

```bash
# Pooled endpoint for connections using PgBouncer
DB_HOST=your.public.db.endpoint

# Direct endpoint used by migrations (bypasses PgBouncer)
DB_HOST_DIRECT=your.public.db.endpoint
```

#### Running Migrations

```bash
# Apply all pending migrations
uv run alembic upgrade head

# Check migration status
uv run alembic current
```

### Documentation Generation

...

### Release Process

This project uses automated semantic versioning:

0. See what's changed: `git log <v tag>..HEAD && git diff <v tag> HEAD --stat`
1. Decide whether the release is a patch, minor or major version
1. Go to Actions → Release and Publish
1. Click "Run workflow"
1. The workflow will:
   - Analyze commits to determine version bump
   - Create a GitHub release
   - Build and push Docker images to GitHub Container Registry

### Contributing

We follow test-driven development:

0. Create a branch
1. Write tests first
1. Implement features
1. Ensure all tests pass
1. Ensure all CI checks pass
1. Make a PR

______________________________________________________________________

## Need Help?

- [Documentation](https://docs.leadr.gg)
- [Discord](https://discord.gg/RMUukcAxSZ)
- [Report an issue](https://github.com/LEADR-official/leadr-oss/issues)

______________________________________________________________________

*Built with ❤️ for the indie game dev community*

![Umami pixel](https://cloud.umami.is/p/5cIK2JMht "Umami pixel")
