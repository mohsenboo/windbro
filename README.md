# WindBro Enhanced Edition

An unofficial Windows client that routes your PC's traffic through Windscribe HTTPS proxy servers using your own Windscribe account.

This fork focuses on improving proxy connectivity, DNS handling, traffic routing, and connection verification — particularly on networks where standard VPN connections or proxy handshakes may be blocked.

## Screenshots

\<p align="center">   \<img src="docs/home.png" width="24%" alt="WindBro Home">   \<img src="docs/servers.png" width="24%" alt="Server Selection">   \<img src="docs/data.png" width="24%" alt="Data Usage">   \<img src="docs/settings.png" width="24%" alt="Settings"> \</p>

## What Makes This Version Work

The main changes in this fork are focused on making the Windscribe HTTPS proxy connection work more reliably, especially on networks where ordinary VPN connections or proxy handshakes may be blocked.

### 1. Improved Proxy Connection

- Resolves proxy server hostnames before connecting, with fallback to DNS-over-HTTPS (Cloudflare) when normal DNS fails.
- Connects to the resolved IP address while preserving the original hostname for TLS SNI and certificate verification.
- Uses a Chrome TLS fingerprint and TLS fragmentation to help with networks that filter proxy connections. These techniques do not guarantee that filtering will be bypassed.
- Supports multiple proxy server addresses, with automatic health testing and selection between available hosts.

### 2. Reworked DNS and Traffic Routing

- Uses Cloudflare DNS-over-HTTPS and FakeIP DNS handling.
- Routes proxy hostname lookups through real DNS to avoid breaking proxy server resolution.
- Configures strict TUN routing and captures IPv6 traffic to reduce the risk of traffic escaping outside the tunnel.
- Routes the application's own API requests and private network addresses directly.
- Blocks UDP traffic because the HTTPS proxy connection supports TCP, not UDP.

### 3. Connection Verification and Recovery

- Tests server reachability and measures connection latency.
- Verifies the public IP through the local proxy connection after the tunnel starts.
- Stops the connection engine if connection setup fails, avoiding a half-running tunnel.
- Handles cancelled connection attempts and cleans up the engine before reporting an error.

### 4. Built Around sing-box

The connection is handled by **sing-box**, using a configuration generated specifically for this application. The configuration includes proxy authentication, TLS settings, DNS rules, routing rules, and connection health testing.

The goal of these changes is simple: make the proxy connection establish successfully and verify that traffic is actually going through it.

## Installation

**Requirements**

- Windows 10 or Windows 11 (64-bit)
- Python 3.10 or newer

**Steps**

1. Download or clone this repository.

2. Extract the project files.

3. Open a terminal in the project folder.

4. Install the required dependencies:

   ```bash
   python -m pip install -r requirements.txt
   ```

5. Run the application:

   ```bash
   python PyAccess.pyw
   ```

6. Approve the administrator permission request.

7. Sign in with your Windscribe account.

8. Select a server and connect.

The application can offer to download the required sing-box engine.

## Important Limitations

- **TCP only:** UDP traffic is blocked while connected. Some games, calls, and other UDP-dependent applications may not work.
- **Application traffic:** The application's own API requests are routed directly and are not tunnelled.
- **Existing connections:** Applications opened before connecting may need to be restarted.
- **Service dependency:** This project uses Windscribe's private API. Changes to that service may affect compatibility.
- **No guarantee:** TLS fingerprinting and fragmentation do not guarantee that network filtering can be bypassed.
- **Use at your own risk:** This software is provided without warranty.

## Credits and Licence

This project builds on the work of:

- [Original WindBro](https://github.com/rasool-mrr/windbro)
- [Access](https://github.com/acylicide/access)
- [sing-box](https://github.com/SagerNet/sing-box)

Licensed under **GPL-3.0-or-later**. See [LICENSE](LICENSE) and [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md) for details.

This is an unofficial community project and is not affiliated with or endorsed by Windscribe.
