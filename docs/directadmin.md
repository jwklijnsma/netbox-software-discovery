# DirectAdmin and framework detection

The agent can detect the hosting platform and the web frameworks running on a server.

## Platform detection

With `DISCOVER_PLATFORMS=true` (default) the agent reports **DirectAdmin**, **Docker** and **Podman**
as category `platform`, with version and service state. Podman is daemonless, so it is reported as
`installed`.

## Framework detection

Set `DISCOVER_FRAMEWORKS=true`. On a DirectAdmin server (`DIRECTADMIN=auto`) the agent scans
`/home/<user>/domains/<domain>/public_html`, `private_html`, one level of sub-sites and project
folders next to `public_html` (for example a Laravel project whose `public_html` is a symlink to
`project/public`). Each installation is one `framework` item named `WordPress @ user/domain`.

| Framework | Version read from |
|---|---|
| WordPress | `wp-includes/version.php` |
| Drupal | `core/lib/Drupal.php` (D7: `includes/bootstrap.inc`) |
| Joomla | `libraries/src/Version.php` |
| Magento, PrestaShop | `composer.lock` / kernel files |
| Laravel, Symfony, CodeIgniter, Yii, Craft CMS | `composer.lock` |
| Django, Next.js, Nuxt, NestJS, Express | `requirements.txt` / `package.json` |

Versions are read from files only; no site code is executed. Use `FRAMEWORK_PATHS=/var/www` to scan
non-DirectAdmin servers. The agent user needs read access to the home directories; run it as root
or grant read access deliberately.

## DirectAdmin plugin

`directadmin-plugin/netbox_discovery` adds a page to the DirectAdmin web interface. Admins see
whether DirectAdmin, Docker and Podman are installed plus all detected frameworks; resellers and
users see only their own accounts. It needs Python 3 and reuses `frameworks.py` from the agent.

```bash
tar czf netbox_discovery.tar.gz -C directadmin-plugin netbox_discovery
```

Install the archive via **Admin level > Plugin Manager**.
