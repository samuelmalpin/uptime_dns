# Monitor DNS simple CLI

Outil minimal pour monitorer un DNS interne via trois checks répétés toutes les 5s :

- ping vers le serveur DNS
- résolution DNS d'un enregistrement (via `dnspython` en forçant le `nameserver`)
- ping vers `perdu.com` pour vérifier la connectivité externe

Prerequis
- Python 3.8+
- Installer dépendances :

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Usage

```bash
python monitor_dns.py
```

Le script demande l'IP du DNS et le record à résoudre puis affiche une interface CLI mise à jour.
