
import { useState } from "react";
import "./ApiDocumentation.css";

type ApiEndpoint = {
  id: string;
  category: string;
  title: string;
  method: "GET" | "POST";
  path: string;
  description: string;
  request?: Record<string, unknown>;
  response: Record<string, unknown>;
  errors?: string[];
  notes?: string[];
  parameters?: string[];
  fields?: string[];
};

const apiEndpoints: ApiEndpoint[] = [
  // WALLET MANAGEMENT
  {
    id: "create",
    category: "Wallet Management",
    title: "Create Wallet",
    method: "POST",
    path: "/wallet/create",
    description:
      "Creates an encrypted Bitcoin wallet from a seed phrase and generates its companion address types: Legacy, SegWit, Native SegWit, and Taproot.",
    request: {
      wallet_name: "Wallet_1",
      seed: "word1 word2 ... word12",
      password: "123456",
      network: "testnet",
      seed_extension: null,
    },
    response: {
      success: true,
      message: "Wallet created successfully",
      wallet_name: "Wallet_1",
      network: "testnet",
      address: "tb1q...",
    },
    errors: [
      "400 - INVALID_SEED",
      "409 - WALLET_ALREADY_EXISTS",
      "400 - No module named 'bdkpython' (when BDK is missing)",
    ],
    fields: [
      "wallet_name - 1 to 50 characters",
      "seed - 12 words (BIP39 or Electrum SegWit)",
      "password - At least 6 characters",
      "seed_extension - Optional custom passphrase; null if none",
    ],
  },
  {
    id: "restore",
    category: "Wallet Management",
    title: "Restore Wallet",
    method: "POST",
    path: "/wallet/restore",
    description:
      "Restores an existing Bitcoin wallet using its original seed phrase. This can be used with seeds from wallets such as TokenPocket or Electrum.",
    request: {
      wallet_name: "Wallet_1",
      seed: "word1 word2 ... word12",
      password: "123456",
      network: "testnet",
      seed_extension: null,
    },
    response: {
      success: true,
      message: "Wallet created successfully",
      wallet_name: "Wallet_1",
      network: "testnet",
      address: "tb1q...",
    },
    errors: [
      "400 - INVALID_SEED",
      "409 - WALLET_ALREADY_EXISTS",
      "400 - No module named 'bdkpython' (when BDK is missing)",
    ],
    fields: [
      "wallet_name - 1 to 50 characters",
      "seed - 12 words (BIP39 or Electrum SegWit)",
      "password - At least 6 characters",
      "seed_extension - Optional custom passphrase; null if none",
    ],
  },

  // WALLET DETAILS AND SECURITY
  {
    id: "details",
    category: "Wallet Details & Security",
    title: "Wallet Details",
    method: "POST",
    path: "/wallet/details",
    description:
      "Retrieves read-only wallet information, including wallet type, address type, derivation path, and master public key. This endpoint does not return seed phrases or private keys.",
    request: {
      wallet_name: "Wallet_1",
      password: "123456",
      network: "testnet",
      seed_type: "bip84",
    },
    response: {
      success: true,
      wallet_name: "Wallet_1",
      network: "testnet",
      wallet_type: "standard",
      script_type: "p2wpkh",
      script_type_label: "Native SegWit (p2wpkh)",
      seed_type: "bip39",
      seed_type_label: "BIP39",
      has_seed: true,
      has_seed_extension: false,
      derivation_path: "m/84h/1h/0h",
      address: "tb1q...",
      address_derivation_path: "m/84h/1h/0h/0/0",
      master_public_key: "vpub...",
    },
    notes: [
      "An empty seed_type selects the main wallet.",
      "Supported script types: p2pkh (Legacy), p2wpkh-p2sh (Nested SegWit), p2wpkh (Native SegWit), p2tr (Taproot).",
      'For seed_type "taproot", the response uses script_type "p2tr", an m/86h/... derivation path, and xpub/tpub.',
      "Never returns seed phrases or private keys.",
    ],
    fields: [
      "wallet_name - Wallet name",
      "password - App passcode",
      "network - mainnet or testnet",
      "seed_type - Optional address type; empty for main wallet",
    ],
  },
  // {
  //   id: "seed-reveal",
  //   category: "Wallet Details & Security",
  //   title: "Reveal Seed Phrase",
  //   method: "POST",
  //   path: "/wallet/seed/reveal",
  //   description:
  //     "Returns the wallet's original seed words for the Show Seed screen. This is a sensitive operation and should only be called after the user confirms their passcode.",
  //   request: {
  //     wallet_name: "Wallet_1",
  //     password: "123456",
  //     network: "testnet",
  //   },
    // response: {
    //   success: true,
    //   wallet_name: "Wallet_1",
    //   network: "testnet",
    //   seed: "word1 word2 ... word12",
    //   seed_extension: null,
    // },
    // errors: [
    //   "400 - NO_SEED (wallet created from a key instead of a seed)",
    // ],
  //   notes: [
  //     "Requires X-Device-Id and passcode.",
  //     "Only call after explicit user confirmation.",
  //     "Never expose seed phrases in application logs.",
  //   ],
  // },
  {
    id: "addresses",
    category: "Wallet Details & Security",
    title: "Wallet Addresses",
    method: "POST",
    path: "/wallet/addresses",
    description:
      "Retrieves receiving addresses for the supported Bitcoin address types in the same order displayed by the application.",
    request: {
      wallet_name: "Wallet_1",
      password: "123456",
      network: "testnet",
    },
    response: {
      success: true,
      wallet_name: "Wallet_1",
      network: "testnet",
      addresses: [
        {
          seed_type: "bip44",
          label: "Legacy",
          address: "mxYU...",
          old: false,
        },
        {
          seed_type: "bip49",
          label: "SegWit",
          address: "2N2w...",
          old: false,
        },
        {
          seed_type: "bip84",
          label: "Native SegWit",
          address: "tb1q...",
          old: false,
        },
        {
          seed_type: "taproot",
          label: "Taproot",
          address: "tb1p...",
          old: false,
        },
      ],
    },
    notes: [
      "Old address types (old: true) are listed only while they still hold coins.",
      "Only one Native SegWit entry is shown, whichever one holds the coins.",
      "Taproot is unavailable if the server does not have the BDK package.",
      "Requires X-Device-Id and passcode.",
    ],
  },
  {
    id: "receive-address",
    category: "Wallet Details & Security",
    title: "Receive Address",
    method: "POST",
    path: "/wallet/receive/address",
    description:
      "Retrieves a fresh receiving address for the selected Bitcoin address type.",
    request: {
      wallet_name: "Wallet_1",
      password: "123456",
      network: "testnet",
      seed_type: "taproot",
    },
    response: {
      success: true,
      message: "Receive address retrieved successfully",
      wallet_name: "Wallet_1",
      network: "testnet",
      address: "tb1p...",
    },
  },

  // TRANSACTION APIS
  {
    id: "transactions",
    category: "Transaction APIs",
    title: "Transaction History",
    method: "GET",
    path: "/wallet/transactions/{wallet_name}",
    description:
      "Retrieves wallet transaction history from Electrum for the selected address type. Transaction amounts are returned in satoshi.",
    parameters: [
      "wallet_name - Required path parameter",
      "password - Required query parameter",
      "network - Query parameter (mainnet or testnet)",
      "seed_type - Optional query parameter",
    ],
    request: {
      method: "GET",
      example:
        "/wallet/transactions/Wallet_1?password=123456&network=testnet",
    },
    response: {
      success: true,
      network: "testnet",
      transactions: {
        "9f2c...e41a": {
          txid: "9f2c...e41a",
          incoming: true,
          bc_value: 1400,
          bc_balance: 140000,
          fee_sat: null,
          height: 4812300,
          confirmations: 45,
          timestamp: 1795440000,
          date: "2026-11-24T10:40:00",
          label: "",
        },
      },
    },
    errors: ["400 - WALLET_SYNCING"],
    notes: [
      "A wallet that is still syncing returns WALLET_SYNCING after 30 seconds. Retry the request.",
      "incoming: true means received; false means sent.",
      "bc_value is the balance change in satoshi, negative when sent (fee included).",
      "bc_balance is the balance after the transaction in satoshi.",
      "fee_sat contains the known transaction fee in satoshi.",
      "confirmations: 0 means pending.",
      "timestamp is the block time in Unix seconds.",
    ],
  },
  {
    id: "transaction-details",
    category: "Transaction APIs",
    title: "Transaction Details",
    method: "GET",
    path: "/wallet/transaction/{wallet_name}/{txid}",
    description:
      "Retrieves full transaction information, including inputs, outputs, transaction fees, and confirmation status.",
    parameters: [
      "wallet_name - Required path parameter",
      "txid - Required 64-character hexadecimal transaction ID",
      "password - Required query parameter",
      "network - Query parameter",
    ],
    request: {
      method: "GET",
      example:
        "/wallet/transaction/Wallet_1/9f2c...e41a?password=123456&network=testnet",
    },
    response: {
      success: true,
      network: "testnet",
      transaction: {
        txid: "9f2c...e41a",
        vin: [
          {
            txid: "...",
            vout: 0,
            prevout: {
              scriptpubkey_address: "tb1q...",
              value: 50000,
            },
          },
        ],
        vout: [
          {
            scriptpubkey_address: "tb1q...",
            value: 1400,
          },
          {
            scriptpubkey_address: "tb1q...",
            value: 48400,
          },
        ],
        size: 222,
        weight: 561,
        fee: 200,
        status: {
          confirmed: true,
          block_height: 4812300,
          block_time: 1795440000,
        },
      },
    },
    notes: [
      "Testnet uses the Blockstream response format.",
      "Mainnet tries Blockchain.com first and falls back to Blockstream.",
      "Mainnet response fields can differ depending on the provider.",
    ],
  },
  {
    id: "send",
    category: "Transaction APIs",
    title: "Send Bitcoin",
    method: "POST",
    path: "/wallet/send",
    description:
      "Signs and broadcasts a Bitcoin payment. The maximum allowed transaction fee is checked before broadcasting to protect the user from unexpected fee changes.",
    request: {
      wallet_name: "Wallet_1",
      password: "123456",
      receiver_address: "tb1q...",
      amount: 0.0005,
      network: "testnet",
      fee_rate_sat_vb: 6.5,
      rbf: true,
      send_max: false,
      max_fee_satoshi: 917,
      seed_type: null,
    },
    response: {
      success: true,
      message: "Bitcoin transaction broadcast successful",
      network: "testnet",
      transaction_id: "9f2c...e41a",
      amount_btc: "0.00050000",
      amount_satoshi: 50000,
      fee_satoshi: 917,
      fee_btc: "0.00000917",
      rbf: true,
    },
    errors: [
      "FEE_CHANGED - Actual transaction fee exceeds the confirmed maximum fee.",
    ],
    notes: [
      "max_fee_satoshi is the fee displayed on the confirmation screen.",
      "If the actual fee exceeds max_fee_satoshi, the transaction is refused and nothing is sent.",
      "RBF indicates Replace-By-Fee support.",
    ],
  },

  // BLOCKCHAIN EXPLORER
  {
    id: "explorer-address",
    category: "Blockchain Explorer",
    title: "Explore Address",
    method: "POST",
    path: "/explorer/address",
    description:
      "Retrieves the balance, total received, total sent, and transaction count of any Bitcoin address using Blockstream.",
    request: {
      address: "tb1q...",
      network: "testnet",
    },
    response: {
      success: true,
      address: "tb1q...",
      network: "testnet",
      balance_satoshi: 140000,
      balance_btc: 0.0014,
      total_received_satoshi: 190000,
      total_received_btc: 0.0019,
      total_sent_satoshi: 50000,
      total_sent_btc: 0.0005,
      transaction_count: 3,
      provider: "Blockstream",
    },
  },
  {
    id: "explorer-transaction",
    category: "Blockchain Explorer",
    title: "Explore Transaction",
    method: "POST",
    path: "/explorer/transaction",
    description:
      "Retrieves blockchain transaction details using a transaction ID. Includes transaction version, locktime, fee, confirmation status, inputs, and outputs.",
    request: {
      txid: "9f2c...e41a",
      network: "testnet",
    },
    response: {
      success: true,
      txid: "9f2c...e41a",
      network: "testnet",
      version: 2,
      locktime: 0,
      fee_satoshi: 917,
      confirmed: true,
      block_height: 4812300,
      confirmations: 45,
      inputs: [
        {
          txid: "...",
          vout: 1,
          prevout: {
            scriptpubkey_address: "tb1q...",
            value: 140000,
          },
        },
      ],
      outputs: [
        {
          scriptpubkey_address: "tb1q...",
          value: 50000,
        },
      ],
    },
    fields: [
      "txid - 64-character hexadecimal transaction ID",
      "network - mainnet or testnet",
    ],
  },
];

const categories = [
  "Wallet Management",
  "Wallet Details & Security",
  "Transaction APIs",
  "Blockchain Explorer",
];

const ApiDocumentation = () => {
  const [activeApi, setActiveApi] = useState("create");
  const [copied, setCopied] = useState(false);
  const [searchQuery, setSearchQuery] = useState("");

  const selectedApi =
    apiEndpoints.find((api) => api.id === activeApi) ?? apiEndpoints[0];

  const activeIndex = apiEndpoints.findIndex(
    (api) => api.id === selectedApi.id
  );

  const filteredApis = apiEndpoints.filter((api) => {
    const search = searchQuery.toLowerCase().trim();

    return (
      api.title.toLowerCase().includes(search) ||
      api.category.toLowerCase().includes(search) ||
      api.path.toLowerCase().includes(search) ||
      api.method.toLowerCase().includes(search)
    );
  });

  const handleSearch = (value: string) => {
    setSearchQuery(value);

    if (!value.trim()) return;

    const search = value.toLowerCase().trim();

    const matchingApis = apiEndpoints.filter(
      (api) =>
        api.title.toLowerCase().includes(search) ||
        api.category.toLowerCase().includes(search) ||
        api.path.toLowerCase().includes(search) ||
        api.method.toLowerCase().includes(search)
    );

    if (
      matchingApis.length > 0 &&
      !matchingApis.some((api) => api.id === activeApi)
    ) {
      setActiveApi(matchingApis[0].id);
      setCopied(false);
    }
  };

  const changeApi = (id: string) => {
    setActiveApi(id);
    setCopied(false);

    document.querySelector(".docs-main")?.scrollTo({
      top: 0,
      behavior: "smooth",
    });

    window.scrollTo({
      top: 0,
      behavior: "smooth",
    });
  };

  const copyCode = async (data: Record<string, unknown>) => {
    try {
      await navigator.clipboard.writeText(
        JSON.stringify(data, null, 2)
      );

      setCopied(true);

      window.setTimeout(() => {
        setCopied(false);
      }, 2000);
    } catch {
      setCopied(false);
    }
  };

  const renderCodeBlock = (
    data: Record<string, unknown>,
    label: string
  ) => (
    <div className="docs-code-section">
      <div className="docs-code-header">
        <span>{label}</span>

        <button
          type="button"
          className="docs-copy-button"
          onClick={() => copyCode(data)}
        >
          {copied ? "Copied!" : "Copy"}
        </button>
      </div>

      <pre className="docs-code-block">
        <code>{JSON.stringify(data, null, 2)}</code>
      </pre>
    </div>
  );

  const renderListSection = (
    title: string,
    items: string[],
    className = ""
  ) => {
    if (!items.length) return null;

    return (
      <section className={`docs-detail-section ${className}`}>
        <h3>{title}</h3>

        <ul className="docs-detail-list">
          {items.map((item, index) => (
            <li key={`${title}-${index}`}>{item}</li>
          ))}
        </ul>
      </section>
    );
  };

  const previousApi = apiEndpoints[activeIndex - 1];
  const nextApi = apiEndpoints[activeIndex + 1];

  return (
    <div className="api-docs-page">
      {/* PAGE HEADER */}
      <div className="docs-page-header">
        <div className="docs-breadcrumb">
          <span>Developer</span>
          <span>/</span>
          <span>API Documentation</span>
        </div>

        <div className="docs-heading-row">
          <div>
            <h1>API Documentation</h1>

            <p>
              Explore the CoinStep API and integrate Bitcoin wallet
              functionality into your applications.
            </p>
          </div>

          <span className="docs-version">API v1.0</span>
        </div>
      </div>

      {/* DOCUMENTATION LAYOUT */}
      <div className="docs-layout">
        {/* SIDEBAR */}
        <aside className="docs-sidebar">
          <div className="docs-sidebar-heading">
            <span>CoinStep API</span>
            <span className="docs-sidebar-version">v1.0</span>
          </div>

          <div className="docs-search">
            <input
              type="search"
              placeholder="Search endpoints..."
              value={searchQuery}
              onChange={(event) => handleSearch(event.target.value)}
              aria-label="Search API endpoints"
            />
          </div>

          <nav className="docs-sidebar-nav">
            {categories.map((category) => {
              const categoryApis = filteredApis.filter(
                (api) => api.category === category
              );

              if (categoryApis.length === 0) return null;

              return (
                <div className="docs-nav-group" key={category}>
                  <h3 className="docs-nav-category">{category}</h3>

                  <div className="docs-nav-items">
                    {categoryApis.map((api) => (
                      <button
                        type="button"
                        key={api.id}
                        className={`docs-nav-item ${
                          activeApi === api.id ? "active" : ""
                        }`}
                        onClick={() => changeApi(api.id)}
                      >
                        <span className="docs-nav-item-title">
                          {api.title}
                        </span>

                        <span
                          className={`docs-nav-method ${api.method.toLowerCase()}`}
                        >
                          {api.method}
                        </span>
                      </button>
                    ))}
                  </div>
                </div>
              );
            })}

            {filteredApis.length === 0 && (
              <div className="docs-no-results">
                No matching endpoints found.
              </div>
            )}
          </nav>

          <div className="docs-sidebar-footer">
            <span className="docs-status-dot" />
            <span>Documentation Reference</span>
          </div>
        </aside>

        {/* MAIN CONTENT */}
        <main className="docs-main">
          <div className="docs-content">
            {/* ENDPOINT INTRODUCTION */}
            <div className="docs-endpoint-category">
              {selectedApi.category}
            </div>

            <div className="docs-endpoint-heading">
              <h2>{selectedApi.title}</h2>
              <p>{selectedApi.description}</p>
            </div>

            {/* ENDPOINT URL */}
            <div className="docs-endpoint-url">
              <span
                className={`docs-method-badge ${selectedApi.method.toLowerCase()}`}
              >
                {selectedApi.method}
              </span>

              <code>{selectedApi.path}</code>
            </div>

            {/* PARAMETERS */}
            {selectedApi.parameters &&
              selectedApi.parameters.length > 0 && (
                <section className="docs-detail-section">
                  <h3>Parameters</h3>

                  <div className="docs-parameters-list">
                    {selectedApi.parameters.map((parameter, index) => {
                      const [name, ...description] =
                        parameter.split(" - ");

                      return (
                        <div
                          className="docs-parameter-item"
                          key={`${name}-${index}`}
                        >
                          <code>{name}</code>
                          <span>{description.join(" - ")}</span>
                        </div>
                      );
                    })}
                  </div>
                </section>
              )}

            {/* REQUEST */}
            {selectedApi.request &&
              renderCodeBlock(
                selectedApi.request,
                "Request Example"
              )}

            {/* RESPONSE */}
            {renderCodeBlock(
              selectedApi.response,
              "Response Example"
            )}

            {/* FIELDS */}
            {selectedApi.fields &&
              renderListSection(
                "Field Requirements",
                selectedApi.fields,
                "docs-fields-section"
              )}

            {/* ERRORS */}
            {selectedApi.errors &&
              renderListSection(
                "Error Responses",
                selectedApi.errors,
                "docs-errors-section"
              )}

            {/* NOTES */}
            {selectedApi.notes &&
              renderListSection(
                "Important Notes",
                selectedApi.notes,
                "docs-notes-section"
              )}

            {/* PREVIOUS AND NEXT NAVIGATION */}
            <div className="docs-pagination">
              {previousApi ? (
                <button
                  type="button"
                  className="docs-pagination-item previous"
                  onClick={() => changeApi(previousApi.id)}
                >
                  <span className="docs-pagination-label">
                    Previous endpoint
                  </span>

                  <span className="docs-pagination-title">
                    ← {previousApi.title}
                  </span>
                </button>
              ) : (
                <div />
              )}

              {nextApi && (
                <button
                  type="button"
                  className="docs-pagination-item next"
                  onClick={() => changeApi(nextApi.id)}
                >
                  <span className="docs-pagination-label">
                    Next endpoint
                  </span>

                  <span className="docs-pagination-title">
                    {nextApi.title} →
                  </span>
                </button>
              )}
            </div>
          </div>
        </main>
      </div>
    </div>
  );
};

export default ApiDocumentation;
