import { Link } from "react-router-dom";
import "./Developer.css";

const apiFeatures = [
  {
    title: "Wallet Management APIs",
    description:
      "Create new Bitcoin wallets, restore existing wallets, and manage encrypted wallet information securely.",
    endpoints: "POST /wallet/create · POST /wallet/restore",
  },
  {
    title: "Wallet Details & Security APIs",
    description:
      "Retrieve wallet details, reveal seed phrases after passcode verification, and manage receiving addresses.",
    endpoints:
      "POST /wallet/details · POST /wallet/seed/reveal · POST /wallet/addresses",
  },
  {
    title: "Transaction APIs",
    description:
      "Retrieve wallet transaction history, view complete transaction details, and send Bitcoin payments.",
    endpoints: "GET /wallet/transactions · POST /wallet/send",
  },
  {
    title: "Blockchain Explorer APIs",
    description:
      "Retrieve blockchain address balances, transaction totals, and detailed transaction information.",
    endpoints:
      "POST /explorer/address · POST /explorer/transaction",
  },
];

const Developer = () => {
  return (
    <main className="developer-page">
      {/* HERO SECTION */}
      <section className="developer-hero">
        <div className="developer-container developer-hero-grid">
          <div className="developer-hero-content">
            <p className="developer-eyebrow">
              COINSTEP FOR DEVELOPERS
            </p>

            <h1>
              Build Bitcoin Applications
              <span> with CoinStep APIs.</span>
            </h1>

            <p className="developer-description">
              Integrate Bitcoin wallet creation, wallet restoration,
              address management, blockchain transactions, and
              explorer functionality into your applications using
              CoinStep backend APIs.
            </p>

            <div className="developer-actions">
              <Link
                to="/api-docs"
                className="developer-primary-btn"
              >
                Explore APIs
              </Link>

              <a
                href="#developer-example"
                className="developer-secondary-btn"
              >
                View Example
              </a>
            </div>
          </div>

          <div className="developer-code-card">
            <div
              className="developer-code-top"
              aria-hidden="true"
            >
              <span />
              <span />
              <span />
            </div>

            <pre>
              <code>{`const response = await fetch(
  "/wallet/create",
  {
    method: "POST",
    headers: {
      "Content-Type": "application/json"
    },
    body: JSON.stringify({
      wallet_name: "Wallet_1",
      seed: "<YOUR_SEED_PHRASE>",
      password: "<YOUR_PASSWORD>",
      network: "testnet",
      seed_extension: null
    })
  }
);

const data = await response.json();

console.log(data);`}</code>
            </pre>
          </div>
        </div>
      </section>

      {/* API FEATURES SECTION */}
      <section
        className="developer-api-section"
        id="developer-api"
      >
        <div className="developer-container">
          <div className="developer-section-heading">
            <p className="developer-eyebrow">
              COINSTEP BACKEND APIS
            </p>

            <h2>
              Everything You Need to
              <span> Build with CoinStep</span>
            </h2>

            <p>
              Explore CoinStep backend endpoints for wallet
              management, security, Bitcoin transactions,
              and blockchain explorer services.
            </p>
          </div>

          <div className="developer-api-grid">
            {apiFeatures.map((feature) => (
              <article
                className="developer-api-card"
                key={feature.title}
              >
                <div
                  className="developer-api-icon"
                  aria-hidden="true"
                >
                  {"</>"}
                </div>

                <h3>{feature.title}</h3>

                <p>{feature.description}</p>

                <small className="developer-api-endpoints">
                  {feature.endpoints}
                </small>

                <Link
                  to="/api-docs"
                  className="developer-api-link"
                >
                  View API
                  <span aria-hidden="true">→</span>
                </Link>
              </article>
            ))}
          </div>

          <div className="developer-docs-action">
            <Link
              to="/api-docs"
              className="developer-primary-btn"
            >
              Explore All API Endpoints
              <span aria-hidden="true">→</span>
            </Link>
          </div>
        </div>
      </section>

      {/* API EXAMPLE SECTION */}
      <section
        className="developer-example-section"
        id="developer-example"
      >
        <div className="developer-container developer-example-grid">
          <div className="developer-example-copy">
            <p className="developer-eyebrow">
              SIMPLE API INTEGRATION
            </p>

            <h2>
              Integrate CoinStep
              <span> Into Your Application.</span>
            </h2>

            <p>
              Create and manage Bitcoin wallets using
              CoinStep backend APIs. Send requests,
              process responses, and integrate wallet
              functionality into your applications.
            </p>

            <Link
              to="/api-docs"
              className="developer-primary-btn"
            >
              Read API Documentation
              <span aria-hidden="true">→</span>
            </Link>
          </div>

          <div className="developer-example-code">
            <div
              className="developer-code-top"
              aria-hidden="true"
            >
              <span />
              <span />
              <span />
            </div>

            <pre>
              <code>{`POST /wallet/send

{
  "wallet_name": "Wallet_1",
  "password": "<YOUR_PASSWORD>",
  "receiver_address": "tb1q...",
  "amount": 0.0005,
  "network": "testnet",
  "fee_rate_sat_vb": 6.5,
  "rbf": true,
  "send_max": false,
  "max_fee_satoshi": 917,
  "seed_type": null
}`}</code>
            </pre>
          </div>
        </div>
      </section>
    </main>
  );
};

export default Developer;