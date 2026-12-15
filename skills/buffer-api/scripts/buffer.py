#!/usr/bin/env python3
"""Buffer GraphQL API helper. Reads the API key from $BUFFER_API_KEY or the macOS Keychain and never prints it.

  buffer.py orgs                                   organizations on the account
  buffer.py channels [--org ID]                    connected channels (id, service, type, name)
  buffer.py posts [--status S] [--channel ID] [--first N] [--org ID]
                                                   posts, S = scheduled | sent | draft | error (repeatable)
  buffer.py upload FILE [--org ID]                 upload media (<= 100 MB, one tus request); prints the asset
  buffer.py asset ID [--org ID]                    asset status (ready / processing / failed)
  buffer.py create SPEC.json [--yes]               createPost; without --yes only prints what would be sent
  buffer.py delete POST_ID [--yes]                 deletePost; without --yes only says what would be deleted
  buffer.py gql QUERY|@FILE [--vars JSON] [--allow-mutation]
                                                   raw GraphQL; mutations refused unless --allow-mutation

Key lookup: $BUFFER_API_KEY, else `security find-generic-password -s $BUFFER_KEYCHAIN_SERVICE -w`
(service defaults to buffer-api-key). Exit code 1 on any GraphQL or HTTP error.
"""
import argparse, base64, json, os, subprocess, sys, urllib.error, urllib.request

API = "https://api.buffer.com"
UPLOADS = "https://uploads.buffer.com/uploads"
UA = "buffer-skills/1.0"


def die(msg):
    print(f"error: {msg}", file=sys.stderr)
    sys.exit(1)


def api_key():
    k = os.environ.get("BUFFER_API_KEY", "").strip()
    if k:
        return k
    svc = os.environ.get("BUFFER_KEYCHAIN_SERVICE", "buffer-api-key")
    try:
        k = subprocess.run(["security", "find-generic-password", "-s", svc, "-w"],
                           capture_output=True, text=True, check=True).stdout.strip()
    except (FileNotFoundError, subprocess.CalledProcessError):
        die(f"no API key: set BUFFER_API_KEY or add a Keychain item with service '{svc}' "
            f"(security add-generic-password -a \"$USER\" -s {svc} -w)")
    if not k or any(c.isspace() for c in k):
        die(f"the Keychain item '{svc}' is empty or contains whitespace; recreate it")
    return k


def report_limits(headers):
    rl = headers.get("RateLimit")
    if rl and os.environ.get("BUFFER_SHOW_LIMITS"):
        print(f"[rate limit] {rl}", file=sys.stderr)


def http(url, body, headers):
    req = urllib.request.Request(url, data=body, method="POST",
                                 headers={"Authorization": f"Bearer {api_key()}", "User-Agent": UA, **headers})
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            report_limits(r.headers)
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        report_limits(e.headers)
        detail = e.read().decode(errors="replace")[:500]
        if e.code == 429:
            die(f"rate limited (429). RateLimit: {e.headers.get('RateLimit')}. {detail}")
        die(f"HTTP {e.code}: {detail}")
    except urllib.error.URLError as e:
        die(f"network error: {e.reason}")


def gql(query, variables=None):
    body = json.dumps({"query": query, "variables": variables or {}}).encode()
    _, raw = http(API, body, {"Content-Type": "application/json"})
    d = json.loads(raw)
    if d.get("errors"):
        die("GraphQL: " + "; ".join(e.get("message", "?") for e in d["errors"]))
    return d["data"]


def out(obj):
    print(json.dumps(obj, indent=2, ensure_ascii=False))


def org_id(given):
    if given:
        return given
    orgs = gql("query { account { organizations { id name } } }")["account"]["organizations"]
    if len(orgs) != 1:
        die("the account has %d organizations; pass --org (see `buffer.py orgs`)" % len(orgs))
    return orgs[0]["id"]


def mutation_error(payload):
    """createPost/deletePost return a union: success, or an error type that carries `message`."""
    if payload.get("message") and not payload.get("post") and not payload.get("id"):
        die(f"{payload.get('__typename', 'MutationError')}: {payload['message']}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("orgs")
    p = sub.add_parser("channels"); p.add_argument("--org")
    p = sub.add_parser("posts"); p.add_argument("--org"); p.add_argument("--status", action="append")
    p.add_argument("--channel", action="append"); p.add_argument("--first", type=int, default=20)
    p = sub.add_parser("upload"); p.add_argument("file"); p.add_argument("--org")
    p = sub.add_parser("asset"); p.add_argument("id"); p.add_argument("--org")
    p = sub.add_parser("create"); p.add_argument("spec"); p.add_argument("--yes", action="store_true")
    p = sub.add_parser("delete"); p.add_argument("id"); p.add_argument("--yes", action="store_true")
    p = sub.add_parser("gql"); p.add_argument("query"); p.add_argument("--vars")
    p.add_argument("--allow-mutation", action="store_true")
    a = ap.parse_args()

    if a.cmd == "orgs":
        out(gql("query { account { organizations { id name } } }")["account"]["organizations"])

    elif a.cmd == "channels":
        q = """query($org: OrganizationId!) { channels(input: {organizationId: $org}) {
                 id service type name displayName isQueuePaused hasActiveMemberDevice } }"""
        out(gql(q, {"org": org_id(a.org)})["channels"])

    elif a.cmd == "posts":
        flt = {}
        if a.status: flt["status"] = a.status
        if a.channel: flt["channelIds"] = a.channel
        q = """query($first: Int, $input: PostsInput!) { posts(first: $first, input: $input) {
                 edges { node { id status channelId dueAt createdAt text } }
                 pageInfo { hasNextPage endCursor } } }"""
        inp = {"organizationId": org_id(a.org), "filter": flt,
               "sort": [{"field": "dueAt", "direction": "asc"}]}
        d = gql(q, {"first": a.first, "input": inp})["posts"]
        out({"posts": [e["node"] for e in d["edges"]], "pageInfo": d["pageInfo"]})

    elif a.cmd == "upload":
        path = a.file
        if not os.path.isfile(path): die(f"no such file: {path}")
        size = os.path.getsize(path)
        if size > 100 * 1024 * 1024: die("file over 100 MB: use a tus client with chunking (see SKILL.md)")
        b64 = lambda s: base64.b64encode(s.encode()).decode()
        meta = f"filename {b64(os.path.basename(path))},organizationId {b64(org_id(a.org))}"
        with open(path, "rb") as f:
            data = f.read()
        _, raw = http(UPLOADS, data, {"Tus-Resumable": "1.0.0", "Content-Type": "application/offset+octet-stream",
                                      "Upload-Length": str(size), "Upload-Metadata": meta})
        out(json.loads(raw))

    elif a.cmd == "asset":
        q = """query($input: AssetsInput!) { assets(input: $input) { edges { node { id status type } } } }"""
        d = gql(q, {"input": {"organizationId": org_id(a.org), "ids": [a.id]}})["assets"]["edges"]
        out(d[0]["node"] if d else {"id": a.id, "status": "not found"})

    elif a.cmd == "create":
        with open(a.spec) as f:
            spec = json.load(f)
        for req in ("channelId", "schedulingType"):
            if req not in spec: die(f"spec is missing {req}")
        if not a.yes:
            print("DRY RUN, nothing sent. createPost input:", file=sys.stderr)
            out(spec)
            print("Re-run with --yes after the user approves this exact post.", file=sys.stderr)
            return
        q = """mutation($input: CreatePostInput!) { createPost(input: $input) {
                 __typename
                 ... on PostActionSuccess { post { id status channelId dueAt text } }
                 ... on MutationError { message } } }"""
        r = gql(q, {"input": spec})["createPost"]
        mutation_error(r)
        out(r["post"])

    elif a.cmd == "delete":
        if not a.yes:
            print(f"DRY RUN: would delete post {a.id}. Deleting in Buffer does not remove an already "
                  "published post from the network. Re-run with --yes after the user approves.", file=sys.stderr)
            return
        q = """mutation($input: DeletePostInput!) { deletePost(input: $input) {
                 __typename ... on DeletePostSuccess { id } ... on VoidMutationError { message } } }"""
        r = gql(q, {"input": {"id": a.id}})["deletePost"]
        mutation_error(r)
        out(r)

    elif a.cmd == "gql":
        q = a.query
        if q.startswith("@"):
            with open(q[1:]) as f:
                q = f.read()
        if q.lstrip().startswith("mutation") and not a.allow_mutation:
            die("this is a mutation: get the user's approval, then pass --allow-mutation")
        out(gql(q, json.loads(a.vars) if a.vars else None))


if __name__ == "__main__":
    main()
