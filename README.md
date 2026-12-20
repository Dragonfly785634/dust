<div align="center">

<img src="docs/images/banner.svg" alt="Dust: block apps and websites on your iPhone" width="100%">

<br>
<br>

<a href="docs/installation.md">Installation</a> |
<a href="docs/architecture.md">Architecture</a> |
<a href="docs/development.md">Development</a> |
<a href="LICENSE">License</a>

<br>

**Block the apps and websites you choose on your iPhone, and make it stick.**

Dust supervises the phone and installs a locked profile.<br>
The block can't be removed on the phone except by erasing it.

[![License: MIT](https://img.shields.io/badge/license-MIT-black)](LICENSE)
![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-black)
![iOS 15+](https://img.shields.io/badge/iOS-15%2B-black)

</div>

> [!WARNING]
> **Setup erases the iPhone.** Back up everything first. Restoring a backup made before setup
> removes the restrictions.

## How it works

```mermaid
flowchart LR
    A["Your computer<br>Dust + your key"] -- USB --> B["Supervised iPhone"]
    B --> C["Locked profile"]
    C --> D["Chosen apps and<br>websites blocked"]
```

The phone enforces the block on its own, so it doesn't need to stay connected. To change what's
blocked, you need your key and its password.

## Key features

- **Pick from your phone:** choose from a searchable list of the apps installed on it.
- **Websites too:** block sites alongside apps.
- **Only what you choose:** Dust adds no other limits to the phone.
- **Change it without erasing:** once the phone is set up, updates leave your data alone.
- **Encrypted key:** your key is protected by a password, and you can back it up.
- **Lockout warnings:** Dust asks again before blocking authenticator, VPN and work-access apps.

## Quick start

You need an iPhone on iOS 15 or newer, a USB cable, and Python 3.10+. Dust is written for Ubuntu on
WSL, which also needs [usbipd-win](docs/installation.md) on Windows.

> [!NOTE]
> On iOS 27 and newer, app blocking may not work, because Apple deprecated the setting Dust uses.

**1. Install**, from the repository root:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

**2. Start Dust:**

```bash
python3 -m dust
```

**3. Block apps.** Plug in and unlock the iPhone, then open **iphone Restrictions** and choose:

1. **Add Apps to Block List** to pick from the apps on the phone.
2. **Set Restrictions** to erase the phone and lock it. Nothing is erased until you type `ERASE`.

**4. Back up your key** with **Security Keys › Export Key Info**. Keep the file private and off this
computer. Without the key and its password, the only way to remove the block is to erase the phone.

### Changing what's blocked

Use **Update Restrictions** to block or unblock apps and websites. It doesn't erase the phone.

## License

Licensed under the [MIT License](LICENSE). © 2026 Anthony Leviticus
