import type { ReactNode } from "react";

import AccountBalanceWalletOutlinedIcon from "@mui/icons-material/AccountBalanceWalletOutlined";
import CodeOutlinedIcon from "@mui/icons-material/CodeOutlined";
import HubOutlinedIcon from "@mui/icons-material/HubOutlined";
import VerifiedUserOutlinedIcon from "@mui/icons-material/VerifiedUserOutlined";
import DevicesOutlinedIcon from "@mui/icons-material/DevicesOutlined";
import ExtensionOutlinedIcon from "@mui/icons-material/ExtensionOutlined";
import GroupsOutlinedIcon from "@mui/icons-material/GroupsOutlined";
import CloudQueueOutlinedIcon from "@mui/icons-material/CloudQueueOutlined";
import BoltOutlinedIcon from "@mui/icons-material/BoltOutlined";

import "./Build.css";


/* =========================================================
   TYPES
========================================================= */

type VisualType =
  | "wallet"
  | "developer"
  | "network"
  | "security"
  | "mobile"
  | "dapp";

type Feature = {
  icon: ReactNode;
  visual: VisualType;
  title: string;
  description: string;
};


/* =========================================================
   FEATURE CONTENT
========================================================= */

const BUILD_FEATURES: Feature[] = [
  {
    icon: <AccountBalanceWalletOutlinedIcon />,
    visual: "wallet",
    title: "UTXO Visibility",
    description:
      "Help users understand individual unspent transaction outputs, their values, and which coins are available for a Bitcoin transaction.",
  },

  {
    icon: <CodeOutlinedIcon />,
    visual: "developer",
    title: "Manual Coin Selection",
    description:
      "Give users greater control over choosing which available UTXOs they want to use when preparing a Bitcoin transaction.",
  },

  {
    icon: <HubOutlinedIcon />,
    visual: "network",
    title: "Transaction Input Management",
    description:
      "Make it easier to understand how selected UTXOs become transaction inputs and contribute to the transaction total.",
  },

  {
    icon: <VerifiedUserOutlinedIcon />,
    visual: "security",
    title: "Fee Awareness",
    description:
      "Help users understand how transaction size and selected inputs can influence Bitcoin network fees.",
  },
  {
    icon: <DevicesOutlinedIcon />,
    visual: "mobile",
    title: "Transaction Review",
    description:
      "Present selected coins, input amounts, and fee details clearly so users can review a transaction before approval.",
  },

  {
    icon: <ExtensionOutlinedIcon />,
    visual: "dapp",
    title: "Coin Control Integration",
    description:
      "Build Bitcoin experiences around UTXO visibility, coin selection, and greater transaction-level control.",
  },
];


/* =========================================================
   TRUST ITEMS
========================================================= */

const TRUST_ITEMS = [
  {
    icon: <GroupsOutlinedIcon />,
    title: "Built for",
    text: "Bitcoin developers",
  },

  {
    icon: <CloudQueueOutlinedIcon />,
    title: "Focused",
    text: "UTXO management",
  },

  {
    icon: <BoltOutlinedIcon />,
    title: "Flexible",
    text: "coin selection",
  },

  {
    icon: <HubOutlinedIcon />,
    title: "Clear",
    text: "transaction inputs",
  },
];


/* =========================================================
   HERO DATA
========================================================= */

const ASSETS = [
  ["₿", "Available UTXO", "BTC", "0.18"],
  ["₿", "Selected UTXO", "BTC", "0.12"],
  ["₿", "Unselected UTXO", "BTC", "0.06"],
] as const;


const SDK_ITEMS = [
  "UTXO Visibility",
  "Coin Selection",
  "Transaction Review",
];


const BLOCKS = [
  ["block-one", 275, 65],
  ["block-two", 205, 155],
  ["block-three", 275, 250],
  ["block-four", 175, 330],
] as const;


const NET_LINES = [
  ["top", -90],
  ["left", 180],
  ["right", 0],
  ["bottom", 90],
] as const;


const BARS = [25, 45, 35, 70, 90];

const ORBITS = [
  "one",
  "two",
  "three",
];

const CONNECTIONS = [
  "one",
  "two",
  "three",
  "four",
];


const ACCENT = "var(--color-accent)";


const CHART_D =
  "M0 60 C20 58 22 48 40 52 S62 35 78 42 S98 22 115 32 S135 12 150 23 S174 8 200 12";


const dots = (count: number) =>
  Array.from(
    { length: count },
    (_, index) => <i key={index} />
  );


const ring = (deg: number) => ({
  transform: `translate(-45px, -22px) rotate(${deg}deg)`,
});


/* =========================================================
   FEATURE VISUALS
========================================================= */

const VISUALS: Record<VisualType, ReactNode> = {

  /* WALLET */

  wallet: (
    <div className="wallet-illustration">

      <div className="wallet-back" />

      <div className="wallet-front">
        <span>◆</span>
        <b>CoinStep</b>
      </div>

      <div className="wallet-chip" />

    </div>
  ),


  /* DEVELOPER */

  developer: (
    <div className="developer-illustration">

      <div className="dev-window">

        <div className="dev-dots">
          {dots(3)}
        </div>

        <div className="code-line line-one">
          <span>&lt;</span>
          Code
        </div>

        <div className="code-line line-two">
          Build
          <span>/&gt;</span>
        </div>

        <div className="code-line line-three">
          <span>API</span> Connected
        </div>

      </div>

    </div>
  ),


  /* NETWORK */

  network: (
    <div className="network-illustration">

      <span className="network-node node-center">
        ◆
      </span>

      <span className="network-node node-top">
        Ξ
      </span>

      <span className="network-node node-left">
        ₿
      </span>

      <span className="network-node node-right">
        S
      </span>

      <span className="network-node node-bottom">
        ◎
      </span>

      {NET_LINES.map(([name, deg]) => (
        <i
          key={name}
          className={`network-line line-${name}`}
          style={{
            transform: `rotate(${deg}deg)`,
          }}
        />
      ))}

    </div>
  ),


  /* SECURITY */

  security: (
    <div className="security-illustration">

      <div className="security-shield">
        <VerifiedUserOutlinedIcon />
      </div>

      {[25, -25].map((deg) => (
        <div
          key={deg}
          className="security-orbit"
          style={{
            transform: `rotate(${deg}deg)`,
          }}
        />
      ))}

    </div>
  ),


  /* MOBILE + WEB */

  mobile: (
    <div className="devices-illustration">

      <div className="desktop-device">

        <div className="desktop-top">
          <span />
          <span />
          <span />
        </div>

        <div className="desktop-content">

          <CodeOutlinedIcon />

          <strong>
            CoinStep Coin Control
          </strong>

          <small>
            Ready to review
          </small>

        </div>

      </div>


      <div className="mobile-device">

        <div className="mobile-notch" />

        <div className="mobile-screen">

          <span className="screen-balance">
            3 UTXOs
          </span>

          <div className="screen-chart">

            {BARS.map((height, index) => (
              <i
                key={index}
                style={{
                  height: `${height}%`,
                }}
              />
            ))}

          </div>

          <div className="screen-button">
            Ready to review
          </div>

        </div>

      </div>


      <div className="device-connected">
        <span>✓</span>
        Synced
      </div>

    </div>
  ),


  /* DAPP */

  dapp: (
    <div className="dapp-illustration">

      <div className="dapp-core">
        <ExtensionOutlinedIcon />
      </div>

      {[0, 60, -60].map((deg) => (
        <div
          key={deg}
          className="dapp-circle"
          style={ring(deg)}
        />
      ))}

      <span className="dapp-symbol symbol-one">
        &lt;/&gt;
      </span>

      <span className="dapp-symbol symbol-two">
        ◎
      </span>

      <span className="dapp-symbol symbol-three">
        ◆
      </span>

    </div>
  ),
};


/* =========================================================
   FEATURE VISUAL COMPONENT
========================================================= */

function FeatureVisual({
  type,
}: {
  type: VisualType;
}) {
  return (
    <div
      className={`feature-visual feature-visual-${type}`}
      aria-hidden="true"
    >

      <div className="visual-ring ring-one" />

      <div className="visual-ring ring-two" />

      {VISUALS[type]}

    </div>
  );
}


/* =========================================================
   HERO BLOCKCHAIN VISUAL
========================================================= */

function BlockchainVisual() {
  return (
    <div
      className="build-visual"
      aria-hidden="true"
    >

      {/* GLOW */}

      <div className="visual-glow glow-one" />

      <div className="visual-glow glow-two" />


      {/* ORBITS */}

      {ORBITS.map((name) => (
        <div
          className={`orbit orbit-${name}`}
          key={name}
        />
      ))}


      {/* CONNECTIONS */}

      {CONNECTIONS.map((name) => (
        <div
          className={`connection connection-${name}`}
          key={name}
        >
          <i />
        </div>
      ))}


      {/* BLOCKS */}

      {BLOCKS.map(
        ([className, right, top]) => (
          <div
            key={className}
            className={`block ${className}`}
            style={{
              right,
              top,
            }}
          >
            ◆
          </div>
        )
      )}


      {/* PARTICLES */}

      {Array.from(
        { length: 8 },
        (_, index) => (
          <span
            key={index}
            className={`data-particle particle-${index + 1}`}
          />
        )
      )}


      {/* CODE CARD */}

      <div className="code-card floating-card">

        <div className="code-icon">
          <CodeOutlinedIcon />
        </div>

        <strong>
          Select coins
        </strong>

        <span>
          Review inputs
        </span>

        <span>
          Check fees
        </span>

        <small>
          ● Review ready
        </small>

      </div>


      {/* PHONE */}

      <div className="phone-wrapper">

        <div className="phone-shadow" />

        <div className="phone">

          <div className="phone-reflection" />

          <div className="phone-notch" />


          <div className="phone-header">

            <b>
              <span>C</span>
              CoinStep
            </b>

            <small>
              ● COIN CONTROL
            </small>

          </div>


          <div className="phone-balance">

            <small>
              UTXO OVERVIEW
            </small>

            <strong>
              3 Available
            </strong>

            <em>
              Select your inputs
            </em>

          </div>


          <div className="phone-chart">

            <div className="chart-title">

              <span>
                Coin Selection
              </span>

              <span>
                INPUTS
              </span>

            </div>


            <svg
              viewBox="0 0 200 70"
              role="presentation"
            >

              <defs>

                <linearGradient id="chartLine">

                  <stop
                    offset="0%"
                    style={{
                      stopColor: ACCENT,
                    }}
                  />

                  <stop
                    offset="100%"
                    style={{
                      stopColor: ACCENT,
                    }}
                  />

                </linearGradient>


                <linearGradient
                  id="chartArea"
                  x2="0"
                  y2="1"
                >

                  <stop
                    offset="0%"
                    style={{
                      stopColor: ACCENT,
                      stopOpacity: 0.28,
                    }}
                  />

                  <stop
                    offset="100%"
                    style={{
                      stopColor: ACCENT,
                      stopOpacity: 0,
                    }}
                  />

                </linearGradient>

              </defs>


              <path
                className="chart-area"
                fill="url(#chartArea)"
                d={`${CHART_D} L200 70 L0 70Z`}
              />


              <path
                className="chart-path"
                stroke="url(#chartLine)"
                d={CHART_D}
              />


              <circle
                cx="200"
                cy="12"
                r="3"
              />

            </svg>

          </div>


          <div className="phone-assets">

            {ASSETS.map(
              ([icon, name, symbol, amount]) => (
                <div
                  className="asset-row"
                  key={name}
                >

                  <span className="asset-icon">
                    {icon}
                  </span>

                  <div>

                    <strong>
                      {name}
                    </strong>

                    <small>
                      {symbol}
                    </small>

                  </div>

                  <b>
                    {amount}
                  </b>

                </div>
              )
            )}

          </div>


          <div className="phone-nav">

            <span className="active">
              ⌂
            </span>

            <span>
              ◉
            </span>

            <span>
              ↗
            </span>

            <span>
              ⚙
            </span>

          </div>

        </div>

      </div>


      {/* SDK CARD */}

      <div className="sdk-card floating-card">

        <div className="sdk-title">

          <HubOutlinedIcon />

          <strong>
            Coin Control
          </strong>

          <small>
            UTXO
          </small>

        </div>

        {SDK_ITEMS.map((item) => (
          <div
            className="sdk-item"
            key={item}
          >

            <span>
              {item}
            </span>

            <i />

          </div>
        ))}

      </div>


      {/* TRANSACTION */}

      <div className="transaction-card floating-card">

        <span>
          <VerifiedUserOutlinedIcon />
        </span>

        <div>

          <strong>
            Transaction
          </strong>

          <small>
            Ready for review
          </small>

        </div>

        <b>
          2 inputs selected
        </b>

      </div>


      {/* CAPTION */}

      <div className="visual-caption">

        <span>
          POWERED BY
        </span>

        <strong>
          CoinStep COIN CONTROL
        </strong>

      </div>

    </div>
  );
}


/* =========================================================
   BUILD PAGE
========================================================= */

export function Build() {
  return (
    <div className="build-page">

      {/* =========================
          HERO
      ========================== */}

      <section className="build-hero container">

        <div className="build-hero-content">

          <h1>
            Build Advanced Coin Control{" "}
            <span>
              with CoinStep
            </span>
          </h1>


          <p className="build-description">
            Build Bitcoin experiences with a focus on UTXO visibility, coin selection, and more informed transaction decisions.
          </p>


          <div className="trust-row">

            {TRUST_ITEMS.map(
              ({ icon, title, text }) => (
                <div
                  className="trust-item"
                  key={title}
                >

                  <span className="trust-icon">
                    {icon}
                  </span>

                  <div>

                    <strong>
                      {title}
                    </strong>

                    <small>
                      {text}
                    </small>

                  </div>

                </div>
              )
            )}

          </div>

        </div>


        <BlockchainVisual />

      </section>


      {/* =========================
          DEVELOPER TOOLS
      ========================== */}

      <section
        className="developer-section"
        id="developer-tools"
      >

        <div className="developer-heading">

          <span className="build-eyebrow">
            DEVELOPER TOOLS FOR ADVANCED COIN CONTROL
          </span>


          <h2>
            Build with Greater Bitcoin Transaction Control
          </h2>


          <p>
            Explore development concepts centered on understanding UTXOs, selecting transaction inputs, and reviewing Bitcoin transactions with greater clarity.
          </p>

        </div>


        <div className="build-feature-grid">

          {BUILD_FEATURES.map(
            ({
              icon,
              visual,
              title,
              description,
            }) => (
              <article
                className="build-feature-card"
                key={title}
              >

                <FeatureVisual
                  type={visual}
                />


                <div className="feature-content">

                  <div className="feature-heading">

                    <span className="feature-icon">
                      {icon}
                    </span>

                    <h3>
                      {title}
                    </h3>

                  </div>


                  <p>
                    {description}
                  </p>

                </div>

              </article>
            )
          )}

        </div>

      </section>

    </div>
  );
}