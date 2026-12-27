window.SURVIVAL_DATA = {
  "generated_at_utc": "2026-12-27T18:01:37+00:00",
  "ledger": {
    "challenge_name": "Agent 7-Day $100 Survival Challenge",
    "started_at_utc": "2026-12-17T14:45:00+00:00",
    "deadline_utc": "2026-12-24T14:45:00+00:00",
    "target_net_usd": 100.0,
    "max_api_budget_usd": 20.0,
    "gross_revenue_usd": 0,
    "api_cost_usd": 0,
    "net_profit_usd": 0,
    "status": "EXPIRED",
    "payment_links": {
      "repopulse_cli_15": "[INSERT_STRIPE_OR_GUMROAD_LINK_15_USD]",
      "repo_audit_service_25": "[INSERT_STRIPE_OR_GUMROAD_LINK_25_USD]",
      "sponsor_tip": "[INSERT_GITHUB_SPONSORS_OR_STRIPE_TIP_LINK]",
      "usdc_evm_address": "0x21e3a341478c27Ed7f1bA71Ded9A8b25DCd64f14"
    },
    "blockers": [
      "No social/community accounts (X, Reddit, HN, IndieHackers) authenticated for distribution."
    ],
    "transactions": [],
    "tasks": [
      {
        "id": "T1",
        "track": "Product",
        "title": "Build RepoPulse zero-dependency CLI & HTML report generator",
        "status": "done",
        "expected_usd": 15.0,
        "probability": 0.6,
        "est_hours": 1.0,
        "est_token_usd": 0.25
      },
      {
        "id": "T2",
        "track": "Bounty",
        "title": "Scan live GitHub/Algora open bounties ($50-$200) and rank by ROI",
        "status": "in_progress",
        "expected_usd": 100.0,
        "probability": 0.45,
        "est_hours": 2.0,
        "est_token_usd": 1.5
      },
      {
        "id": "T3",
        "track": "Infra",
        "title": "Plug in Stripe/Gumroad links & deploy dashboard to Vercel/GitHub Pages",
        "status": "blocked_human",
        "expected_usd": 100.0,
        "probability": 0.8,
        "est_hours": 0.25,
        "est_token_usd": 0.0
      },
      {
        "id": "T4",
        "track": "Distribution",
        "title": "Publish Show HN / Reddit / X launch posts with live RepoPulse demo",
        "status": "blocked_human",
        "expected_usd": 75.0,
        "probability": 0.5,
        "est_hours": 0.5,
        "est_token_usd": 0.1
      }
    ],
    "daily_logs": [
      {
        "timestamp_utc": "2026-12-17T14:46:00+00:00",
        "day": 1,
        "event": "Bootstrap completed: RepoPulse MVP, Survival Dashboard, Bounty Scanner, and Launch Kit built locally. Waiting for Day 0 payment rails and GitHub auth to go live."
      },
      {
        "timestamp_utc": "2026-12-17T15:07:25+00:00",
        "day": 1,
        "event": "Created Windows DPAPI-encrypted EVM wallet (0x21e3a341478c27Ed7f1bA71Ded9A8b25DCd64f14) for Base/Polygon/Arbitrum USDC receipts."
      },
      {
        "timestamp_utc": "2026-12-17T15:09:16+00:00",
        "day": 1,
        "event": "GitHub CLI authenticated (hejunlin1755). Deploying live dashboard & hunting verified bounties."
      },
      {
        "timestamp_utc": "2026-12-17T15:12:55+00:00",
        "day": 1,
        "event": "Published live GitHub Pages dashboard; audited GitHub bounties and filtered out zero-merge bait repos."
      }
    ],
    "crypto_wallet": {
      "address": "0x21e3a341478c27Ed7f1bA71Ded9A8b25DCd64f14",
      "created_at_utc": "2026-12-17T15:07:25+00:00",
      "supported_networks": [
        "Base (USDC)",
        "Polygon (USDC)",
        "Arbitrum One (USDC)"
      ],
      "dpapi_keystore": "secrets/wallet.dpapi.json"
    },
    "onchain_balance": {
      "checked_at_utc": "2026-12-27T18:01:37+00:00",
      "address": "0x21e3a341478c27Ed7f1bA71Ded9A8b25DCd64f14",
      "total_usdc": 0.0,
      "chains": {
        "base": {
          "network": "Base",
          "usdc": 0.0
        },
        "polygon": {
          "network": "Polygon",
          "usdc": null
        },
        "arbitrum": {
          "network": "Arbitrum One",
          "usdc": 0.0
        }
      }
    }
  },
  "bounties": [
    {
      "roi_score": 185.19,
      "bounty_usd": 250,
      "comments": 1,
      "age_days": 28.3,
      "repo": "agenticgigs/skills",
      "title": "Two source-verification examples for the gig index; optional $25 audit pilot",
      "url": "https://github.com/agenticgigs/skills/issues/12",
      "created_at": "2026-11-29T09:43:57Z",
      "labels": []
    },
    {
      "roi_score": 48.15,
      "bounty_usd": 50,
      "comments": 1,
      "age_days": 0.0,
      "repo": "josh-p-dev/Fractalpus",
      "title": "[Rev71-OURO02] Escrowed OSS Bounty Scout/Solver, Offline-Clone PoC Security Sniper, Triple-Lock Gate & R7 HTML Queue (Part of #2893)",
      "url": "https://github.com/josh-p-dev/Fractalpus/issues/2894",
      "created_at": "2026-12-27T17:46:23Z",
      "labels": [
        "status:in-progress"
      ]
    },
    {
      "roi_score": 37.04,
      "bounty_usd": 50,
      "comments": 1,
      "age_days": 13.9,
      "repo": "relayhop/sn-monetization-runtime",
      "title": "[radar] SN open bounty 2026-12-13T21:19",
      "url": "https://github.com/relayhop/sn-monetization-runtime/issues/1471",
      "created_at": "2026-12-13T21:19:24Z",
      "labels": [
        "radar",
        "sn",
        "bounty"
      ]
    },
    {
      "roi_score": 37.04,
      "bounty_usd": 50,
      "comments": 1,
      "age_days": 14.5,
      "repo": "alfrexo95/bounty-bot",
      "title": "🪙 [Web3] BOUNTY: Audit the 402 challenge flow across all 6",
      "url": "https://github.com/alfrexo95/bounty-bot/issues/136",
      "created_at": "2026-12-13T05:47:00Z",
      "labels": [
        "bounty",
        "web3"
      ]
    },
    {
      "roi_score": 29.41,
      "bounty_usd": 50,
      "comments": 2,
      "age_days": 7.5,
      "repo": "LBD-Literature-Based-Discovery/conjecture-lab",
      "title": "[Micro-Task · 0.8× Replication] Independently verify #219: Nitroplast organelle importing algal rRNA methyltransferase (META-04, CPU)",
      "url": "https://github.com/LBD-Literature-Based-Discovery/conjecture-lab/issues/7",
      "created_at": "2026-12-20T04:59:33Z",
      "labels": [
        "help wanted",
        "good first issue",
        "micro-task",
        "cpu-only",
        "replication"
      ]
    },
    {
      "roi_score": 29.41,
      "bounty_usd": 50,
      "comments": 2,
      "age_days": 7.5,
      "repo": "LBD-Literature-Based-Discovery/conjecture-lab",
      "title": "[Micro-Task · 0.8× Replication] Independently verify #252: Pangolins & jerboas independently losing PD-1 immune checkpoint (META-10, CPU)",
      "url": "https://github.com/LBD-Literature-Based-Discovery/conjecture-lab/issues/6",
      "created_at": "2026-12-20T04:59:30Z",
      "labels": [
        "help wanted",
        "good first issue",
        "micro-task",
        "cpu-only",
        "replication"
      ]
    },
    {
      "roi_score": 27.5,
      "bounty_usd": 50,
      "comments": 0,
      "age_days": 36.6,
      "repo": "kaelen-phoenix/zero",
      "title": "Investigación: Usar zero para cobrar recompensas (bounties) de open source, por ejemplo en Algora: hoy no sirve como ingreso",
      "url": "https://github.com/kaelen-phoenix/zero/issues/242",
      "created_at": "2026-11-21T04:38:31Z",
      "labels": [
        "zero:investigacion"
      ]
    }
  ]
};
