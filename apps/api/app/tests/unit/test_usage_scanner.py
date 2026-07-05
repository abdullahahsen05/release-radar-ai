from app.services.github.fetcher import SnapshotFile
from app.services.scanner.detectors import detect_special_usages
from app.services.scanner.usage_scanner import module_to_package, scan_usages


def _src(path: str, content: str) -> SnapshotFile:
    return SnapshotFile(path=path, file_type="source", content=content, content_hash="x" * 64)


def test_module_to_package() -> None:
    assert module_to_package("stripe") == "stripe"
    assert module_to_package("stripe/webhooks") == "stripe"
    assert module_to_package("@prisma/client") == "@prisma/client"
    assert module_to_package("@supabase/supabase-js/dist/module") == "@supabase/supabase-js"
    assert module_to_package("./local") is None
    assert module_to_package("../up") is None
    assert module_to_package("@/lib/db") is None
    assert module_to_package("node:fs") is None


def test_import_detection() -> None:
    file = _src(
        "app/page.tsx",
        'import React from "react";\n'
        "import { z } from 'zod'\n"
        'import type { NextConfig } from "next";\n'
        'import "./globals.css";\n'
        'import styles from "@/styles/home.module.css";\n',
    )
    records = scan_usages([file], {"react", "zod", "next"})
    assert [(r.package_name, r.usage_type, r.line_start) for r in records] == [
        ("react", "import", 1),
        ("zod", "import", 2),
        ("next", "import", 3),
    ]


def test_require_and_dynamic_import_detection() -> None:
    file = _src(
        "src/server.js",
        'const stripe = require("stripe")(process.env.KEY);\nconst mod = await import("zod");\n',
    )
    records = scan_usages([file], {"stripe", "zod"})
    assert [(r.package_name, r.usage_type) for r in records] == [
        ("stripe", "require"),
        ("zod", "dynamic_import"),
    ]


def test_unknown_packages_and_comments_skipped() -> None:
    file = _src(
        "src/a.ts",
        '// import fake from "left-pad"\nimport real from "unknown-pkg";\n',
    )
    assert scan_usages([file], {"react"}) == []


def test_snippet_captured() -> None:
    file = _src("src/a.ts", 'import Stripe from "stripe";')
    records = scan_usages([file], {"stripe"})
    assert records[0].snippet == 'import Stripe from "stripe";'


def test_stripe_detectors() -> None:
    file = _src(
        "app/api/billing/route.ts",
        'import Stripe from "stripe";\n'
        "const stripe = new Stripe(process.env.STRIPE_SECRET_KEY!);\n"
        "export async function POST(req: Request) {\n"
        "  const event = stripe.webhooks.constructEvent(body, sig, secret);\n"
        "  const session = await stripe.checkout.sessions.create({});\n"
        "}\n",
    )
    records = detect_special_usages([file], {"stripe", "next"})
    types = {r.usage_type for r in records}
    assert "stripe_client" in types
    assert "stripe_webhook" in types
    assert "stripe_checkout" in types
    assert "next_route_handler" in types


def test_prisma_and_supabase_detectors() -> None:
    file = _src(
        "lib/db.ts",
        'import { PrismaClient } from "@prisma/client";\n'
        "export const prisma = new PrismaClient();\n"
        'import { createClient } from "@supabase/supabase-js";\n'
        "const supabase = createClient(url, key);\n"
        "await supabase.auth.signInWithPassword({});\n",
    )
    records = detect_special_usages([file], {"@prisma/client", "@supabase/supabase-js"})
    types = {r.usage_type for r in records}
    assert types == {"prisma_client", "supabase_client", "supabase_auth"}


def test_next_middleware_detector_requires_path() -> None:
    middleware = _src(
        "middleware.ts",
        "export function middleware(request: NextRequest) {}\n",
    )
    other = _src("lib/middleware-helpers.ts", "export function middleware(x) {}\n")
    records = detect_special_usages([middleware, other], {"next"})
    assert len(records) == 1
    assert records[0].file_path == "middleware.ts"
    assert records[0].usage_type == "next_middleware"


def test_detectors_skipped_when_package_not_present() -> None:
    file = _src("src/pay.ts", "const s = new Stripe(key);")
    assert detect_special_usages([file], {"react"}) == []
