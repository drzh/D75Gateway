# Local runtime resources

Run `python3 -m d75gateway.resource_setup --init-dirs` from the repository root to
create local `hosts/` and `audio/` directories. Import validated host lists and
AMBE banks with `python3 -m d75gateway.resource_setup`, or supply explicit source
paths. These directories are ignored by Git. Public source archives contain no
real speech banks or host snapshots. Only use or redistribute assets when you
have the necessary rights. Do not store tokens or runtime state here.

See [runtime resources](../../docs/resources.md).
