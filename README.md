# ha-update-guardian

Home Assistant custom integration (HACS) that reviews pending `update.*` entities before you install them.

It watches Matter OTA firmware, add-ons (OTBR, Matter Server) and Home Assistant Core/OS/HACS updates, pulls release notes and Matter DCL metadata, asks Mistral for a risk summary and sends a notification with Install / Defer / Skip buttons. Critical updates run an HA backup first.

Status: early development (config flow scaffold only).

## Requirements

- Home Assistant 2025.1.0+
- Mistral API key

## Install via HACS

1. Add `https://github.com/antoninalewicka/ha-update-guardian` as a custom repository (Integration).
2. Install **HA Update Guardian** and restart Home Assistant.
3. Add the integration under **Settings -> Devices & Services**.

## Local dev

```bash
make setup
make lint
make test
```

## License

MIT
