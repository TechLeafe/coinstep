
import type { ReactNode } from "react";

import AccountBalanceWalletOutlinedIcon from "@mui/icons-material/AccountBalanceWalletOutlined";
import PaymentsOutlinedIcon from "@mui/icons-material/PaymentsOutlined";
import SwapHorizOutlinedIcon from "@mui/icons-material/SwapHorizOutlined";
import SavingsOutlinedIcon from "@mui/icons-material/SavingsOutlined";
import AssessmentOutlinedIcon from "@mui/icons-material/AssessmentOutlined";
import VerifiedUserOutlinedIcon from "@mui/icons-material/VerifiedUserOutlined";
import KeyOutlinedIcon from "@mui/icons-material/KeyOutlined";
import HubOutlinedIcon from "@mui/icons-material/HubOutlined";
import DevicesOutlinedIcon from "@mui/icons-material/DevicesOutlined";
import CheckCircleOutlineRoundedIcon from "@mui/icons-material/CheckCircleOutlineRounded";
import ArrowForwardRoundedIcon from "@mui/icons-material/ArrowForwardRounded";

import walletPhones from "../assets/images/mobiledark&light.png";
import securityShield from "../assets/images/sheild.png";

import "./Platform.css";

/* =========================================================
   TYPES
========================================================= */

type PlatformVisualType =
  | "wallet"
  | "buy"
  | "swap"
  | "staking"
  | "dapp"
  | "portfolio";

type PlatformFeature = {
  icon: ReactNode;
  visual: PlatformVisualType;
  title: string;
  description: string;
};

/* =========================================================
   PLATFORM FEATURES
========================================================= */

const PLATFORM_FEATURES: PlatformFeature[] = [
  {
    icon: <AccountBalanceWalletOutlinedIcon />,
    visual: "wallet",
    title: "UTXO Management",
    description:
      "Get a clearer view of individual unspent transaction outputs and understand how your available coins are organized.",
  },
  {
    icon: <PaymentsOutlinedIcon />,
    visual: "buy",
    title: "Coin Visibility",
    description:
      "Review available coins and their details before building a transaction, giving you better visibility over your Bitcoin funds.",
  },
  {
    icon: <SwapHorizOutlinedIcon />,
    visual: "swap",
    title: "Manual Coin Selection",
    description:
      "Choose the coins you want to use for a transaction instead of relying entirely on automatic selection.",
  },
  {
    icon: <SavingsOutlinedIcon />,
    visual: "staking",
    title: "Transaction Fee Awareness",
    description:
      "Understand the fee information associated with a transaction and review its impact before proceeding.",
  },
  {
    icon: <KeyOutlinedIcon />,
    visual: "dapp",
    title: "Privacy Considerations",
    description:
      "Understand how selected coins are used together in a transaction and make more informed coin-selection decisions.",
  },
  {
    icon: <AssessmentOutlinedIcon />,
    visual: "portfolio",
    title: "Transaction Review",
    description:
      "Review selected inputs, transaction outputs, and fee details before confirming a transaction.",
  },
];

/* =========================================================
   JOURNEY
========================================================= */

const PLATFORM_JOURNEY = [
  {
    number: "01",
    title: "View Your UTXOs",
    text:
      "Understand your available unspent transaction outputs and review the coins available for spending.",
  },
  {
    number: "02",
    title: "Select Your Coins",
    text:
      "Choose the coins you want to include when preparing a Bitcoin transaction.",
  },
  {
    number: "03",
    title: "Configure Your Transaction",
    text:
      "Review the transaction details, including recipients, outputs, and applicable fees.",
  },
  {
    number: "04",
    title: "Review Before Signing",
    text:
      "Check the selected inputs and transaction information before approving the transaction.",
  },
  {
    number: "05",
    title: "Confirm Your Transaction",
    text:
      "Proceed only after reviewing the transaction details and confirming that they are correct.",
  },
];

/* =========================================================
   SECURITY ITEMS
========================================================= */

const SECURITY_ITEMS = [
  "Review Transaction Inputs",
  "Understand Selected Coins",
  "Check Transaction Outputs",
  "Review Fee Information",
  "Confirm Before Proceeding",
];

/* =========================================================
   CAPABILITY VISUALS
========================================================= */

const PLATFORM_VISUALS: Record<PlatformVisualType, ReactNode> = {
  /* UTXO MANAGEMENT */

  wallet: (
    <div className="platform-wallet-illustration">
      <div className="platform-wallet-back" />

      <div className="platform-wallet-front">
        <div className="platform-wallet-brand">
          <span>C</span>
          <b>CoinStep</b>
        </div>

        <strong>UTXO Overview</strong>
      </div>

      <span className="platform-wallet-dot platform-wallet-dot-one" />
      <span className="platform-wallet-dot platform-wallet-dot-two" />
    </div>
  ),

  /* COIN VISIBILITY */

  buy: (
    <div className="platform-buy-illustration">
      <div className="platform-payment-card">
        <div className="platform-payment-chip" />

        <small>Available Coins</small>

        <strong>UTXO Details</strong>
      </div>

      <div className="platform-buy-arrow">
        <ArrowForwardRoundedIcon />
      </div>

      <div className="platform-buy-token">₿</div>
    </div>
  ),

  /* MANUAL COIN SELECTION */

  swap: (
    <div className="platform-swap-illustration">
      <div className="platform-swap-token platform-swap-token-one">
        <span>₿</span>
        <small>Selected</small>
      </div>

      <div className="platform-swap-center">
        <CheckCircleOutlineRoundedIcon />
      </div>

      <div className="platform-swap-token platform-swap-token-two">
        <span>₿</span>
        <small>Available</small>
      </div>

      <div className="platform-swap-line platform-swap-line-one" />
      <div className="platform-swap-line platform-swap-line-two" />
    </div>
  ),

  /* FEE AWARENESS */

  staking: (
    <div className="platform-staking-illustration">
      <div className="platform-staking-orbit" />

      <div className="platform-staking-core">
        <SavingsOutlinedIcon />

        <strong>Network Fee</strong>

        <small>Review</small>
      </div>

      <span className="platform-staking-coin platform-staking-coin-one">
        ₿
      </span>

      <span className="platform-staking-coin platform-staking-coin-two">
        ◎
      </span>

      <span className="platform-staking-coin platform-staking-coin-three">
        ₿
      </span>
    </div>
  ),

  /* PRIVACY CONSIDERATIONS */

  dapp: (
    <div className="platform-dapp-illustration">
      <div className="platform-dapp-window">
        <div className="platform-dapp-window-top">
          <i />
          <i />
          <i />
        </div>

        <div className="platform-dapp-address">
          Coin Selection
        </div>

        <div className="platform-dapp-connect">
          <KeyOutlinedIcon />

          <span>Privacy</span>

          <small>Coin Awareness</small>
        </div>
      </div>

      <div className="platform-dapp-node platform-dapp-node-one">
        ₿
      </div>

      <div className="platform-dapp-node platform-dapp-node-two">
        ◎
      </div>
    </div>
  ),

  /* TRANSACTION REVIEW */

  portfolio: (
    <div className="platform-portfolio-illustration">
      <div className="platform-portfolio-card">
        <div className="platform-portfolio-top">
          <div>
            <small>Transaction</small>
            <strong>Review</strong>
          </div>

          <span>✓</span>
        </div>

        <div className="platform-portfolio-bars">
          {[30, 52, 44, 70, 58, 88, 72].map(
            (height, index) => (
              <i
                key={index}
                style={{ height: `${height}%` }}
              />
            )
          )}
        </div>
      </div>
    </div>
  ),
};

/* =========================================================
   FEATURE VISUAL
========================================================= */

function PlatformFeatureVisual({
  type,
}: {
  type: PlatformVisualType;
}) {
  return (
    <div
      className={`platform-feature-visual platform-feature-visual-${type}`}
      aria-hidden="true"
    >
      <div className="platform-feature-ring platform-feature-ring-one" />
      <div className="platform-feature-ring platform-feature-ring-two" />

      {PLATFORM_VISUALS[type]}
    </div>
  );
}

/* =========================================================
   HERO VISUAL
========================================================= */

function PlatformHeroVisual() {
  return (
    <div className="platform-hero-visual">
      <div className="platform-hero-orbit platform-hero-orbit-one" />
      <div className="platform-hero-orbit platform-hero-orbit-two" />
      <div className="platform-hero-orbit platform-hero-orbit-three" />

      <div className="platform-device">
        <div className="platform-theme-crop">
          <img
            src={walletPhones}
            alt="CoinStep wallet interface"
            className="platform-theme-img"
          />
        </div>
      </div>
    </div>
  );
}

/* =========================================================
   SECURITY VISUAL
========================================================= */

function PlatformSecurityVisual() {
  return (
    <div
      className="platform-security-visual"
      aria-hidden="true"
    >
      <div className="platform-security-orbit platform-security-orbit-one" />
      <div className="platform-security-orbit platform-security-orbit-two" />

      <div className="platform-security-image-wrapper">
        <img
          src={securityShield}
          alt=""
          className="platform-security-image"
        />
      </div>

      <div className="platform-security-card">
        <div className="platform-security-card-icon">
          <KeyOutlinedIcon />
        </div>

        <div>
          <strong>Your Bitcoin</strong>
          <small>Your control</small>
        </div>
      </div>
    </div>
  );
}

/* =========================================================
   COIN CONTROL VISUAL
========================================================= */

function ConnectedWeb3Visual() {
  return (
    <div
      className="platform-network-visual"
      aria-hidden="true"
    >
      <div className="platform-network-ring platform-network-ring-one" />
      <div className="platform-network-ring platform-network-ring-two" />

      <div className="platform-network-core">
        <span>C</span>
        <strong>CoinStep</strong>
      </div>

      <div className="platform-network-node platform-node-wallet">
        <AccountBalanceWalletOutlinedIcon />
        <small>UTXOs</small>
      </div>

      <div className="platform-network-node platform-node-assets">
        <AssessmentOutlinedIcon />
        <small>Selection</small>
      </div>

      <div className="platform-network-node platform-node-dApps">
        <PaymentsOutlinedIcon />
        <small>Fees</small>
      </div>

      <div className="platform-network-node platform-node-chains">
        <HubOutlinedIcon />
        <small>Privacy</small>
      </div>

      <div className="platform-network-line platform-network-line-one" />
      <div className="platform-network-line platform-network-line-two" />
      <div className="platform-network-line platform-network-line-three" />
      <div className="platform-network-line platform-network-line-four" />
    </div>
  );
}

/* =========================================================
   PLATFORM PAGE
========================================================= */

export function Platform() {
  return (
    <div className="platform-page">

      {/* =====================================================
          HERO
      ====================================================== */}

      <section className="platform-hero container">
        <div className="platform-hero-content">
          <h1>
            Advanced Coin Control.{" "}
            <span>
              Complete Transaction Control.
            </span>
          </h1>

          <p className="platform-description">
            Take a more informed approach to Bitcoin transactions.
            Understand your UTXOs, make coin-selection decisions,
            and review transaction details with CoinStep.
          </p>
        </div>

        <PlatformHeroVisual />
      </section>

      {/* =====================================================
          PLATFORM CAPABILITIES
      ====================================================== */}

      <section
        className="platform-capabilities container"
        id="platform-capabilities"
      >
        <div className="platform-section-heading">
          <span className="platform-eyebrow">
            ADVANCED COIN CONTROL
          </span>

          <h2>
            More Visibility.{" "}
            <span>
              More Transaction Control.
            </span>
          </h2>

          <p>
            Explore the key concepts behind coin control,
            from understanding individual UTXOs to reviewing
            the details of a Bitcoin transaction.
          </p>
        </div>

        <div className="platform-feature-grid">
          {PLATFORM_FEATURES.map(
            ({ icon, visual, title, description }) => (
              <article
                className="platform-feature-card"
                key={title}
              >
                <PlatformFeatureVisual type={visual} />

                <div className="platform-feature-content">
                  <div className="platform-feature-heading">
                    <span className="platform-feature-icon">
                      {icon}
                    </span>

                    <h3>{title}</h3>
                  </div>

                  <p>{description}</p>
                </div>
              </article>
            )
          )}
        </div>
      </section>

      {/* =====================================================
          JOURNEY
      ====================================================== */}

      <section
        className="platform-journey-section"
        id="how-it-works"
      >
        <div className="container">
          <div className="platform-section-heading">
            <span className="platform-eyebrow">
              HOW COIN CONTROL WORKS
            </span>

            <h2>
              From UTXO Selection to{" "}
              <span>
                Transaction Confirmation.
              </span>
            </h2>

            <p>
              Understand the important stages of preparing
              a Bitcoin transaction with a coin-control approach.
            </p>
          </div>

          <div className="platform-journey-grid">
            {PLATFORM_JOURNEY.map(
              ({ number, title, text }) => (
                <article
                  className="platform-journey-card"
                  key={number}
                >
                  <span className="platform-step-number">
                    {number}
                  </span>

                  <div className="platform-step-line">
                    <i />
                  </div>

                  <h3>{title}</h3>

                  <p>{text}</p>
                </article>
              )
            )}
          </div>
        </div>
      </section>

      {/* =====================================================
          SECURITY
      ====================================================== */}

      <section className="platform-security-section">
        <div className="platform-security-inner container">
          <PlatformSecurityVisual />

          <div className="platform-security-copy">
            <span className="platform-eyebrow">
              REVIEW BEFORE YOU CONFIRM
            </span>

            <h2>
              Understand What Goes Into{" "}
              <span>
                Every Transaction.
              </span>
            </h2>

            <p className="platform-security-description">
              Coin control is about making informed decisions
              when preparing a Bitcoin transaction. Reviewing
              selected inputs, outputs, and fee information
              helps you understand the transaction before
              you proceed.
            </p>

            <div className="platform-security-list">
              {SECURITY_ITEMS.map((item) => (
                <div
                  className="platform-security-item"
                  key={item}
                >
                  <span>
                    <CheckCircleOutlineRoundedIcon />
                  </span>

                  <strong>{item}</strong>
                </div>
              ))}
            </div>
          </div>
        </div>
      </section>

      {/* =====================================================
          COIN CONTROL OVERVIEW
      ====================================================== */}

      <section className="platform-connected-section container">
        <div className="platform-connected-copy">
          <span className="platform-eyebrow">
            BUILT AROUND BITCOIN COIN CONTROL
          </span>

          <h2>
            Your Coins.{" "}
            <span>
              Your Transaction Decisions.
            </span>
          </h2>

          <p>
            Advanced coin control brings important transaction
            details into focus. Understand your available UTXOs,
            consider which coins to use, review fees, and make
            informed decisions before confirming a transaction.
          </p>

          <div className="platform-connected-points">
            <div>
              <DevicesOutlinedIcon />

              <span>UTXO Visibility</span>
            </div>

            <div>
              <HubOutlinedIcon />

              <span>Informed Coin Selection</span>
            </div>

            <div>
              <VerifiedUserOutlinedIcon />

              <span>Transaction Review</span>
            </div>
          </div>
        </div>

        <ConnectedWeb3Visual />
      </section>
    </div>
  );
}
