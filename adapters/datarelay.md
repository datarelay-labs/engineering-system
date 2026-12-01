# DataRelay optional integrations

These mappings are optional DataRelay organization adapters. They are not universal Engineering System requirements and are not installed by default managed adoption.

## Derived context

DataRelay Atlas is retired. Engineering System development and managed adoption
do not require or bootstrap it. Use the repository's Git/GitHub state, current
Work Packet and actual local evidence for continuation. The provider-neutral
optional derived-context contract in `standards/KNOWLEDGE.md` remains available
without a mandatory service dependency.

The legacy `tools/atlas-context-contract.py` and `tools/atlas-workflow.py` remain
historical adapter/reference tooling; universal adoption does not copy them.

## Owner notification

DataRelay hosts may implement `/usr/lib/engineering-system/owner-notify` with Telegram or another approved transport. The universal managed tools know only the fixed helper contract:

- arguments: `<INFO|COMPLETE|ERROR> <bounded message>`
- success marker: `OWNER_NOTIFY=PASS`
- durable receipt marker when required: `OWNER_NOTIFY_RECEIPT=<opaque receipt>`

Transport credentials and destination selection stay outside adopted repositories and outside caller-controlled Work Packet data. Engineering completion remains separate from notification delivery.
