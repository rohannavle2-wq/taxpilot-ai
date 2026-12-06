# Domain email — exact DNS records for Google Workspace and Zoho Mail

This is a copy-paste checklist for whoever controls the DNS zone. Nothing here
can be done from inside the app: it needs the registrar or DNS host login, and
mailbox creation needs the mail provider account.

Replace `example.com` with your domain and `20261206` with today's date
(DKIM selectors are usually dated at creation).

---

## 1. Google Workspace

### 1.1 MX — receiving mail

| Type | Name / Host | Priority | Value |
|------|-------------|----------|-------|
| MX | `@` (or `example.com`) | 1 | `smtp.google.com` |

Google publishes a single MX target today. Delete any other MX records
first — a leftover record from a previous provider silently blackholes mail.

### 1.2 SPF — authorising senders

| Type | Name | Value |
|------|------|-------|
| TXT | `@` | `v=spf1 include:_spf.google.com ~all` |

One SPF record only. If one already exists, merge the `include:` entries into
it rather than adding a second record — two SPF records means neither is valid.

### 1.3 DKIM — signing outgoing mail

1. Admin console → **Apps → Google Workspace → Gmail → Authenticate email**.
2. Choose a 2048-bit key, selector `google`. Generate.
3. Google shows a TXT record. Publish it, then click **Start authentication**.

| Type | Name | Value |
|------|------|-------|
| TXT | `google._domainkey` | `v=DKIM1; k=rsa; p=<public key Google gives you>` |

The key is long; some DNS hosts split it into two strings. Both parts must be
in the **same** record, concatenated, with no space.

### 1.4 DMARC — policy and reporting

| Type | Name | Value |
|------|------|-------|
| TXT | `_dmarc` | `v=DMARC1; p=none; rua=mailto:dmarc@example.com; ruf=mailto:dmarc@example.com; fo=1; adkim=r; aspf=r; pct=100` |

Start at `p=none` and read the reports for two weeks. Then move to
`p=quarantine`, and to `p=reject` once you are confident nothing legitimate
fails. Jumping straight to `reject` is how a business loses its invoices.

### 1.5 Verification order (do it in this order)

1. Add the domain in the Google Workspace admin console and publish the **TXT
   verification** record it shows.
2. Add MX, wait for propagation (`dig MX example.com +short`).
3. Create the mailbox, send a test mail **to** it from an outside address.
4. Publish SPF, then DKIM, then start authentication in the console.
5. Publish DMARC at `p=none`.
6. Send a test **from** the mailbox to a Gmail address and open
   "Show original" — you want `SPF: pass`, `DKIM: pass`, `DMARC: pass`.

---

## 2. Zoho Mail

### 2.1 MX

| Type | Name | Priority | Value |
|------|------|----------|-------|
| MX | `@` | 10 | `mx.zoho.in` |
| MX | `@` | 20 | `mx2.zoho.in` |
| MX | `@` | 50 | `mx3.zoho.in` |

(Use `zoho.com` instead of `zoho.in` if your Zoho account is on the global
data centre — the admin console shows which.)

### 2.2 SPF

| Type | Name | Value |
|------|------|-------|
| TXT | `@` | `v=spf1 include:zoho.in ~all` |

### 2.3 DKIM

Zoho admin → **Email Authentication → DKIM → Add**. It gives you a selector
(usually `zoho`) and a public key.

| Type | Name | Value |
|------|------|-------|
| TXT | `zoho._domainkey` | `v=DKIM1; k=rsa; p=<public key>` |

Then click **Verify** in Zoho.

### 2.4 DMARC

| Type | Name | Value |
|------|------|-------|
| TXT | `_dmarc` | `v=DMARC1; p=none; rua=mailto:dmarc@example.com; fo=1; pct=100` |

### 2.5 Optional but recommended

| Type | Name | Value | Why |
|------|------|-------|-----|
| CNAME | `mail` | `mail.zoho.in` | webmail access |
| TXT | `@` | `v=spf1 include:zoho.in -all` | hard fail once stable |

---

## 3. Verification commands

```bash
# MX
dig +short MX example.com

# SPF and DMARC
dig +short TXT example.com
dig +short TXT _dmarc.example.com

# DKIM (Google)
dig +short TXT google._domainkey.example.com

# End-to-end: send yourself a mail, then check the headers
# Gmail: open the message -> three dots -> Show original
# Look for: SPF: PASS  DKIM: PASS  DMARC: PASS
```

## 4. What only you can do

- Buy / control the domain and log in to the DNS provider.
- Create the Google Workspace or Zoho account (billing, user licence).
- Create the actual mailboxes and set passwords.
- Approve the DKIM key generation in the provider console.
- Decide the DMARC policy and own the `dmarc@` mailbox that receives reports.

## 5. Wiring the app to it

Set `CONTACT_NOTIFY_EMAIL=hello@example.com` in the server environment. The
contact form stores every message in the database regardless; with that
variable set it also enables the operator inbox endpoint
(`GET /api/contact`) and logs a notification line for your mail relay.
An SMTP relay of your choice plugs in there — the app deliberately does not
ship hard-coded SMTP credentials.
