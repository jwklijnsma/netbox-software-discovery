# NetBox Discovery - DirectAdmin plugin

Shows, inside the DirectAdmin web interface, whether **DirectAdmin**, **Docker** and **Podman** are
present on the server (admin level) and which **frameworks** (WordPress, Symfony, Laravel, Drupal,
Joomla, Magento, PrestaShop, ...) run on each account's domains. Admins see every account, resellers
and users only their own. It is read-only and needs Python 3.

Package and install:

```bash
tar czf netbox_discovery.tar.gz -C directadmin-plugin netbox_discovery
# DirectAdmin: Admin level > Plugin Manager > Install, or:
# or extract it so that /usr/local/directadmin/plugins/netbox_discovery/plugin.conf exists
```

The same detection runs in the NetBox agent: set `DISCOVER_FRAMEWORKS=true` (see the docs).
`lib/frameworks.py` is a copy of `netbox_software_agent/frameworks.py`; a test keeps them identical.
