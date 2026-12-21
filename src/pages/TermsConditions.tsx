
import { Link } from "react-router-dom";
import "../components/Footer.css";

const TermsConditions = () => {
  return (
    <div className="legal-page">
      <div className="legal-container">

        <header className="legal-header">
          <h1>TERMS AND CONDITIONS OF USE</h1>
          <p>Effective Date: 01.12.2026</p>
          <p>Last Updated: 12.12.2026</p>
          <p>Website: www.coinstep.in</p>
        </header>

        <p>
          These Terms and Conditions ("Terms") constitute a legally
          binding agreement between you ("User", "you" or "your")
          and the legal entity operating under the brand name
          CoinStep ("CoinStep", "Company", "we", "us" or "our").
        </p>

        <p>
          The registered legal entity name, registered office
          address and contact details of CoinStep shall be inserted
          upon completion of company registration.
        </p>

        <p>
          By accessing, downloading, connecting to, or using the
          CoinStep platform, you acknowledge that you have read,
          understood and agreed to these Terms.
        </p>

        <p>
          If you do not agree with these Terms, you must
          discontinue using the CoinStep Services.
        </p>

        <section>
          <h2>1. ABOUT COINSTEP</h2>
          <p>
            CoinStep is a technology platform providing a
            decentralised, self-custodial Bitcoin wallet
            application with advanced Bitcoin management and
            coin-control capabilities.
          </p>
          <p>
            CoinStep is designed to give users greater control
            over their Bitcoin transactions through wallet
            management tools, UTXO selection, transaction
            construction and related Bitcoin functionality.
          </p>
          <p>
            The CoinStep platform is exclusively designed to
            support Bitcoin (BTC).
          </p>
          <p>
            CoinStep does not intend to operate as a traditional
            cryptocurrency exchange, bank, deposit-taking
            institution or investment advisory service.
          </p>
          <p>
            The Company's services are intended to provide
            technology infrastructure and software tools that
            enable users to independently manage their Bitcoin.
          </p>
        </section>

        <section>
          <h2>2. DEFINITIONS</h2>
          <p>For the purposes of these Terms:</p>
          <ol>
            <li><strong>Bitcoin (BTC):</strong> The decentralised digital asset operating on the Bitcoin blockchain.</li>
            <li><strong>Wallet:</strong> The CoinStep software interface that enables users to manage Bitcoin addresses, transactions and associated wallet information.</li>
            <li><strong>Self-Custodial Wallet:</strong> A wallet arrangement in which the user retains control of the private keys necessary to authorise transactions.</li>
            <li><strong>Private Keys:</strong> Cryptographic credentials that provide authority to control and spend Bitcoin associated with a wallet.</li>
            <li><strong>Recovery Phrase:</strong> A sequence of cryptographic recovery words used to restore access to a wallet, where supported by the wallet implementation.</li>
            <li><strong>UTXO:</strong> An Unspent Transaction Output representing Bitcoin that has not yet been spent in a subsequent transaction.</li>
            <li><strong>Coin Control:</strong> An advanced wallet feature that allows users to select and manage individual UTXOs when creating Bitcoin transactions.</li>
            <li><strong>Blockchain Network:</strong> The decentralised Bitcoin network responsible for validating and recording Bitcoin transactions.</li>
            <li><strong>Network Fees:</strong> Fees paid to Bitcoin miners for processing and confirming transactions.</li>
          </ol>
        </section>

        <section>
          <h2>3. NATURE AND SCOPE OF SERVICES</h2>
          <p>CoinStep provides Bitcoin wallet software and related technical services.</p>
          <p>The Services may include:</p>
          <ul>
            <li>Bitcoin wallet creation and management.</li>
            <li>Bitcoin receiving and sending functionality.</li>
            <li>Bitcoin address generation and management.</li>
            <li>Advanced UTXO management.</li>
            <li>Manual coin selection and coin-control features.</li>
            <li>Bitcoin transaction construction and broadcasting.</li>
            <li>Transaction fee estimation and selection.</li>
            <li>Transaction history and balance information.</li>
            <li>Bitcoin wallet security and management tools.</li>
            <li>Additional Bitcoin-related functionality introduced through future updates.</li>
          </ul>
          <p>
            CoinStep supports Bitcoin (BTC) only. Other
            cryptocurrencies, tokens, stablecoins and digital
            assets are not supported unless expressly announced
            by the Company through an updated version of these Terms.
          </p>
          <p>
            CoinStep reserves the right to modify, improve,
            introduce or discontinue features in accordance
            with applicable law.
          </p>
        </section>

        <section>
          <h2>4. SELF-CUSTODIAL WALLET STRUCTURE</h2>
          <p>CoinStep is designed to operate on a self-custodial basis.</p>
          <p>
            Under this arrangement, and subject to the actual
            technical implementation:
          </p>
          <ol type="a">
            <li>Users retain control of their private keys.</li>
            <li>Users independently authorize Bitcoin transactions.</li>
            <li>CoinStep does not take possession of or hold users' Bitcoin.</li>
            <li>CoinStep does not maintain a custodial Bitcoin account or pooled customer Bitcoin balance.</li>
            <li>CoinStep does not have the ability to independently initiate or authorise transactions using a user's private keys.</li>
            <li>CoinStep does not guarantee the recovery of Bitcoin or wallet access if a user loses their private keys or recovery phrase.</li>
          </ol>
          <p>
            Users acknowledge that CoinStep's role is limited
            to providing wallet software and associated technical
            functionality, rather than taking custody of their Bitcoin.
          </p>
          <p>
            The above description applies only to features
            implemented in a manner that technically supports
            these statements.
          </p>
        </section>

        <section>
          <h2>5. USER ELIGIBILITY</h2>
          <p>By using CoinStep, you represent and warrant that:</p>
          <ol type="a">
            <li>You are at least 18 years of age or the applicable age of legal majority, whichever is higher.</li>
            <li>You have the legal capacity to enter into these Terms.</li>
            <li>Your use of CoinStep does not violate any applicable laws or regulations.</li>
            <li>You are not using the Services to facilitate unlawful activities.</li>
            <li>You are legally permitted to access and use the Services in your jurisdiction.</li>
          </ol>
          <p>CoinStep reserves the right to restrict access where legally required.</p>
        </section>

        <section>
          <h2>6. WALLET SECURITY AND PRIVATE KEY MANAGEMENT</h2>
          <p>
            Users acknowledge that private key security is
            fundamental to self-custodial Bitcoin ownership.
          </p>
          <p>Users are solely responsible for:</p>
          <ul>
            <li>Safeguarding their private keys and recovery phrases.</li>
            <li>Maintaining secure access to their devices.</li>
            <li>Protecting wallet credentials against unauthorized access.</li>
            <li>Avoiding phishing websites and fraudulent applications.</li>
            <li>Verifying the authenticity of the CoinStep platform.</li>
            <li>Maintaining secure backups of wallet recovery information.</li>
          </ul>
          <p>
            CoinStep will never require users to disclose their
            private keys or recovery phrases to customer support.
          </p>
          <p>
            Users must not share private keys, recovery phrases,
            passwords or other sensitive wallet credentials with
            any person claiming to represent CoinStep.
          </p>
          <p>
            CoinStep cannot recover Bitcoin or restore wallet
            access where the necessary cryptographic credentials
            have been permanently lost.
          </p>
        </section>

        <section>
          <h2>7. ADVANCED COIN CONTROL AND UTXO MANAGEMENT</h2>
          <p>
            CoinStep provides advanced coin-control functionality
            intended to give users greater flexibility in managing
            Bitcoin transactions.
          </p>
          <p>The functionality may allow users to:</p>
          <ol type="a">
            <li>View available UTXOs.</li>
            <li>Select individual UTXOs for transaction construction.</li>
            <li>Manage Bitcoin inputs.</li>
            <li>Review transaction amounts and associated fees.</li>
            <li>Organise available Bitcoin transaction outputs.</li>
            <li>Make informed coin-selection decisions.</li>
          </ol>
          <p>Users acknowledge that UTXO selection can affect:</p>
          <ul>
            <li>Transaction size.</li>
            <li>Network transaction fees.</li>
            <li>Transaction confirmation requirements.</li>
            <li>Blockchain transaction privacy.</li>
            <li>Future UTXO management.</li>
            <li>The amount of Bitcoin available for subsequent transactions.</li>
          </ul>
          <p>
            Users are responsible for reviewing all selected UTXOs
            and transaction details before authorising a transaction.
          </p>
          <p>
            CoinStep does not guarantee enhanced anonymity,
            complete transaction privacy or a reduction in
            transaction fees through the use of coin-control
            functionality.
          </p>
        </section>

        <section>
          <h2>8. BITCOIN TRANSACTIONS AND TRANSACTION AUTHORISATION</h2>
          <p>
            All Bitcoin transactions are subject to the technical
            rules and consensus mechanisms of the Bitcoin blockchain.
          </p>
          <p>Users are responsible for:</p>
          <ol type="a">
            <li>Verifying recipient Bitcoin addresses.</li>
            <li>Confirming transaction amounts.</li>
            <li>Reviewing transaction fees.</li>
            <li>Checking selected transaction inputs and outputs.</li>
            <li>Authorising transactions through their wallet.</li>
            <li>Ensuring sufficient available Bitcoin for the intended transaction and associated fees.</li>
          </ol>
          <p>
            Once a transaction has been broadcast to the Bitcoin
            network, CoinStep cannot guarantee that it can be
            cancelled, reversed or modified.
          </p>
          <p>Bitcoin transactions may be irreversible once confirmed.</p>
          <p>
            CoinStep is not responsible for Bitcoin sent to
            incorrect addresses, incompatible destinations or
            unintended recipients due to user error.
          </p>
        </section>

        <section>
          <h2>9. BITCOIN NETWORK FEES</h2>
          <p>
            Bitcoin network fees are determined by blockchain
            network conditions and transaction characteristics.
          </p>
          <p>CoinStep may provide transaction fee estimation and fee-selection features.</p>
          <p>Users acknowledge that:</p>
          <ul>
            <li>Network fees may fluctuate.</li>
            <li>Fee estimates are not guaranteed.</li>
            <li>Higher network congestion may result in increased fees.</li>
            <li>Low-fee transactions may take longer to confirm.</li>
            <li>Network fees are generally paid to miners and are not automatically revenue earned by CoinStep.</li>
          </ul>
          <p>
            Any separate CoinStep platform or service fee,
            if introduced, will be disclosed before the
            relevant charge is incurred.
          </p>
        </section>

        <section>
          <h2>10. NO CUSTODY, DEPOSITS OR INVESTMENT SERVICES</h2>
          <p>CoinStep provides self-custodial Bitcoin wallet technology.</p>
          <p>CoinStep does not, through its self-custodial wallet functionality:</p>
          <ol type="a">
            <li>Accept Bitcoin deposits into Company-owned custodial wallets.</li>
            <li>Hold or pool customer Bitcoin.</li>
            <li>Provide guaranteed Bitcoin returns.</li>
            <li>Offer interest on Bitcoin balances.</li>
            <li>Provide investment or portfolio management services.</li>
            <li>Guarantee the market value of Bitcoin.</li>
            <li>Provide guaranteed liquidity or redemption services.</li>
          </ol>
          <p>
            Nothing in these Terms constitutes an offer to accept
            deposits or an assurance that Bitcoin can be converted
            into fiat currency through CoinStep.
          </p>
          <p>
            If CoinStep introduces additional services in the future,
            those services may be governed by separate terms and
            regulatory requirements.
          </p>
        </section>

        <section>
          <h2>11. BITCOIN MARKET AND TECHNOLOGY RISKS</h2>
          <p>
            Users understand that Bitcoin involves substantial
            technological, financial and operational risks.
          </p>
          <p>These include:</p>
          <ul>
            <li>Significant fluctuations in Bitcoin market prices.</li>
            <li>Cybersecurity attacks.</li>
            <li>Loss or compromise of private keys.</li>
            <li>Device damage or failure.</li>
            <li>Software vulnerabilities.</li>
            <li>Blockchain network congestion.</li>
            <li>Transaction delays or failures.</li>
            <li>Network forks and protocol changes.</li>
            <li>Regulatory developments.</li>
            <li>Permanent loss of Bitcoin due to user error.</li>
          </ul>
          <p>
            CoinStep does not guarantee the value, stability,
            availability or future performance of Bitcoin.
          </p>
          <p>
            Users assume responsibility for evaluating the
            risks associated with using Bitcoin.
          </p>
        </section>

        <section>
          <h2>12. BLOCKCHAIN NETWORK AND THIRD-PARTY INFRASTRUCTURE</h2>
          <p>CoinStep may interact with third-party infrastructure, including:</p>
          <ul>
            <li>Bitcoin nodes.</li>
            <li>Blockchain data providers.</li>
            <li>Network infrastructure providers.</li>
            <li>Hosting providers.</li>
            <li>Software development libraries.</li>
            <li>Security and analytics services.</li>
          </ul>
          <p>Such services may be operated independently of CoinStep.</p>
          <p>
            CoinStep does not control the Bitcoin blockchain or
            guarantee the availability, accuracy or uninterrupted
            operation of third-party infrastructure.
          </p>
          <p>
            Where third-party services are used, users may be
            subject to the relevant third-party terms and
            privacy policies.
          </p>
        </section>

        <section>
          <h2>13. PROHIBITED ACTIVITIES</h2>
          <p>Users shall not use CoinStep for any unlawful, fraudulent or unauthorised purpose.</p>
          <p>Prohibited activities include:</p>
          <ol type="a">
            <li>Money laundering or terrorist financing.</li>
            <li>Fraudulent Bitcoin transactions.</li>
            <li>Financing illegal activities.</li>
            <li>Sanctions evasion.</li>
            <li>Theft or unauthorised use of digital assets.</li>
            <li>Hacking or unauthorised access to the platform.</li>
            <li>Introducing malware or malicious code.</li>
            <li>Exploiting platform vulnerabilities.</li>
            <li>Interfering with the operation or security of CoinStep.</li>
            <li>Violating applicable laws, regulations or court orders.</li>
          </ol>
          <p>
            CoinStep may investigate suspected misuse and take
            appropriate action, including restricting access to
            its software services where legally permissible.
          </p>
        </section>

        <section>
          <h2>14. REGULATORY AND LEGAL COMPLIANCE</h2>
          <p>CoinStep intends to conduct its operations in accordance with applicable laws and regulations.</p>
          <p>
            The Company will assess and comply with applicable
            legal and regulatory obligations based on its actual
            business activities, operational structure and jurisdiction.
          </p>
          <p>These may include, where applicable:</p>
          <ul>
            <li>Prevention of Money-Laundering Act, 2002 (PMLA).</li>
            <li>Prevention of Money-Laundering Rules, 2005.</li>
            <li>Applicable FIU-IND requirements.</li>
            <li>Information Technology Act, 2000.</li>
            <li>Applicable consumer protection legislation.</li>
            <li>Digital Personal Data Protection Act, 2023 and applicable rules.</li>
            <li>Other applicable Indian and foreign laws.</li>
          </ul>
          <p>
            Where CoinStep's activities fall within the scope
            of a regulated or reporting activity, the Company
            will obtain the necessary registrations and implement
            the applicable compliance requirements before
            undertaking that activity.
          </p>
          <p>
            CoinStep shall not represent itself as registered
            with FIU-IND, licensed by the Reserve Bank of India
            or approved by any government authority unless such
            registration, licence or approval has actually been obtained.
          </p>
        </section>

        <section>
          <h2>15. PLATFORM AVAILABILITY AND MAINTENANCE</h2>
          <p>CoinStep endeavours to provide reliable and secure wallet software.</p>
          <p>However, the Company does not guarantee uninterrupted or error-free availability.</p>
          <p>The Services may be temporarily unavailable due to:</p>
          <ul>
            <li>Maintenance and software upgrades.</li>
            <li>Security incidents.</li>
            <li>Technical failures.</li>
            <li>Internet disruptions.</li>
            <li>Blockchain network issues.</li>
            <li>Third-party infrastructure outages.</li>
            <li>Government restrictions.</li>
            <li>Circumstances beyond the Company's reasonable control.</li>
          </ul>
          <p>
            CoinStep reserves the right to update or modify
            its software to improve performance, functionality
            and security.
          </p>
        </section>

        <section>
          <h2>16. INTELLECTUAL PROPERTY RIGHTS</h2>
          <p>
            All intellectual property rights associated with
            CoinStep, including its trademarks, logos, branding,
            website design, software, user interface, documentation,
            graphics and proprietary materials, belong to the
            Company or its respective licensors.
          </p>
          <p>
            Users are granted a limited, personal, non-exclusive
            and non-transferable right to access and use CoinStep
            in accordance with these Terms.
          </p>
          <p>Users shall not:</p>
          <ol type="a">
            <li>Copy or commercially exploit CoinStep's proprietary materials without permission.</li>
            <li>Reverse engineer or attempt to extract proprietary source code, except where permitted by applicable law.</li>
            <li>Redistribute or modify proprietary software without authorisation.</li>
            <li>Use CoinStep trademarks or branding without written permission.</li>
            <li>Misrepresent any third-party product or service as an official CoinStep service.</li>
          </ol>
        </section>

        <section>
          <h2>17. PRIVACY AND PERSONAL INFORMATION</h2>
          <p>
            CoinStep respects user privacy and will handle
            personal information in accordance with its Privacy
            Policy and applicable data protection laws.
          </p>
          <p>The Privacy Policy will explain:</p>
          <ul>
            <li>What information CoinStep collects.</li>
            <li>How information is processed.</li>
            <li>The purposes of data collection.</li>
            <li>Data storage and security practices.</li>
            <li>Information-sharing practices.</li>
            <li>Applicable user privacy rights.</li>
            <li>Data retention and deletion procedures.</li>
          </ul>
          <p>Users should review the Privacy Policy before using the Services.</p>
          <p>
            Please review our{" "}
            <Link to="/privacy-policy">Privacy Policy</Link>{" "}
            for complete information about how your personal
            information is handled.
          </p>
        </section>

        <section>
          <h2>18. SUSPENSION AND TERMINATION</h2>
          <p>CoinStep may suspend, restrict or discontinue access to its software services where:</p>
          <ol type="a">
            <li>A user violates these Terms.</li>
            <li>A security threat is identified.</li>
            <li>Fraudulent or unlawful activity is suspected.</li>
            <li>The Company is required to comply with applicable law.</li>
            <li>Continued access may compromise the security or integrity of the platform.</li>
            <li>The Services are discontinued or materially modified.</li>
          </ol>
          <p>
            Where CoinStep operates as a self-custodial wallet,
            termination of access to the CoinStep interface does
            not transfer ownership of the user's Bitcoin to CoinStep.
          </p>
          <p>
            Users remain responsible for retaining their private
            keys and recovery information and ensuring that they
            can access their Bitcoin through compatible wallet software.
          </p>
        </section>

        <section>
          <h2>19. LIMITATION OF LIABILITY</h2>
          <p>To the maximum extent permitted by applicable law, CoinStep shall not be liable for:</p>
          <ol type="a">
            <li>Loss of Bitcoin caused by the loss, theft or compromise of private keys or recovery phrases.</li>
            <li>Transactions sent to incorrect Bitcoin addresses.</li>
            <li>Bitcoin price fluctuations.</li>
            <li>Blockchain network failures, delays or congestion.</li>
            <li>Unauthorized access caused by compromised user devices.</li>
            <li>Third-party service interruptions or failures.</li>
            <li>Losses resulting from incorrect UTXO selection or transaction configuration by users.</li>
            <li>Losses arising from events beyond the Company's reasonable control.</li>
            <li>Indirect, incidental or consequential losses arising from the use of the Services.</li>
          </ol>
          <p>
            Nothing in these Terms shall exclude or restrict
            any liability that cannot legally be excluded or
            restricted under applicable law.
          </p>
        </section>

        <section>
          <h2>20. INDEMNIFICATION</h2>
          <p>
            To the extent permitted by applicable law, users
            agree to indemnify and hold harmless CoinStep,
            its directors, officers, employees and authorised
            representatives against third-party claims,
            liabilities and reasonable expenses arising from:
          </p>
          <ol type="a">
            <li>The user's unlawful use of the Services.</li>
            <li>The user's violation of these Terms.</li>
            <li>Fraudulent or unauthorised activities conducted by the user.</li>
            <li>Infringement of third-party rights by the user.</li>
          </ol>
          <p>
            This provision shall not apply to losses attributable
            to CoinStep's own unlawful conduct or non-excludable
            legal obligations.
          </p>
        </section>

        <section>
          <h2>21. CHANGES TO THESE TERMS</h2>
          <p>CoinStep reserves the right to amend, modify or update these Terms from time to time.</p>
          <p>Updated Terms will be published on the official CoinStep website with the revised effective date.</p>
          <p>
            Where changes materially affect users' rights or
            obligations, CoinStep will provide appropriate
            notice and obtain consent where required by law.
          </p>
          <p>
            Continued use of the Services after revised Terms
            become effective shall constitute acceptance to
            the extent permitted by law.
          </p>
        </section>

        <section>
          <h2>22. GOVERNING LAW AND JURISDICTION</h2>
          <p>
            These Terms shall be governed by and interpreted
            in accordance with the laws of India, subject to
            applicable conflict-of-law principles.
          </p>
          <p>
            Any dispute arising out of or relating to these
            Terms shall be subject to the jurisdiction of the
            competent courts at [Insert City, State, India],
            subject to applicable law.
          </p>
          <p>
            Nothing in this provision shall limit any mandatory
            consumer rights or statutory remedies available
            to users.
          </p>
        </section>

        <section>
          <h2>23. FORCE MAJEURE</h2>
          <p>
            CoinStep shall not be liable for any delay or
            failure to perform its obligations resulting from
            circumstances beyond its reasonable control.
          </p>
          <p>
            Such circumstances may include natural disasters,
            government actions, internet failures, power outages,
            cyberattacks, blockchain network disruptions, war,
            civil unrest or other unforeseen events.
          </p>
        </section>

        <section>
          <h2>24. SEVERABILITY</h2>
          <p>
            If any provision of these Terms is determined
            to be invalid, illegal or unenforceable, the
            remaining provisions shall continue in full
            force and effect to the extent permitted by law.
          </p>
        </section>

        <section>
          <h2>25. ENTIRE AGREEMENT</h2>
          <p>
            These Terms, together with the CoinStep Privacy
            Policy and any other applicable policies or
            service-specific agreements, constitute the
            agreement between CoinStep and its users
            concerning the use of the Services.
          </p>
        </section>

        <section>
          <h2>26. CONTACT AND LEGAL NOTICES</h2>
          <p>
            For questions, complaints, support requests or
            legal notices, users may contact CoinStep
            through the following details:
          </p>
          <p>Brand Name: CoinStep</p>
          <p>Official Website: www.coinstep.in</p>
          <p>Support Email: Info@coinstep.in</p>
        </section>

      </div>
    </div>
  );
};

export default TermsConditions;
