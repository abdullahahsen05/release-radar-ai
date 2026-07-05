"""Known-package categorization.

Order matters: the first matching category wins, so security-critical
categories (auth, payments, database) are checked before generic ones.
"""

CATEGORY_PACKAGES: dict[str, set[str]] = {
    "payments": {
        "stripe",
        "@stripe/stripe-js",
        "@stripe/react-stripe-js",
        "@paypal/checkout-server-sdk",
        "braintree",
    },
    "auth": {
        "next-auth",
        "@auth/core",
        "@auth/prisma-adapter",
        "@clerk/nextjs",
        "@clerk/clerk-sdk-node",
        "jsonwebtoken",
        "jose",
        "bcrypt",
        "bcryptjs",
        "passport",
        "@supabase/auth-helpers-nextjs",
        "@supabase/ssr",
    },
    "database": {
        "prisma",
        "@prisma/client",
        "drizzle-orm",
        "mongoose",
        "pg",
        "mysql2",
        "sqlite3",
        "better-sqlite3",
        "@supabase/supabase-js",
        "kysely",
        "typeorm",
        "sequelize",
        "knex",
        "redis",
        "ioredis",
    },
    "framework": {
        "next",
        "react",
        "react-dom",
        "vue",
        "nuxt",
        "svelte",
        "@sveltejs/kit",
        "remix",
        "@remix-run/react",
        "astro",
        "express",
        "fastify",
        "hono",
    },
    "validation": {
        "zod",
        "yup",
        "joi",
        "valibot",
        "ajv",
        "class-validator",
    },
    "styling": {
        "tailwindcss",
        "@mui/material",
        "styled-components",
        "@emotion/react",
        "framer-motion",
        "clsx",
        "class-variance-authority",
        "lucide-react",
        "@radix-ui/react-dialog",
    },
    "security": {
        "helmet",
        "cors",
        "crypto-js",
        "node-forge",
        "sanitize-html",
        "dompurify",
        "isomorphic-dompurify",
    },
    "tooling": {
        "typescript",
        "eslint",
        "prettier",
        "jest",
        "vitest",
        "@playwright/test",
        "cypress",
        "webpack",
        "esbuild",
        "turbo",
        "tsx",
        "ts-node",
        "@types/node",
        "@types/react",
        "postcss",
        "autoprefixer",
    },
}


def categorize_package(package_name: str) -> str | None:
    for category, packages in CATEGORY_PACKAGES.items():
        if package_name in packages:
            return category
    if package_name.startswith("@types/"):
        return "tooling"
    if package_name.startswith("@radix-ui/"):
        return "styling"
    if package_name.startswith(("eslint-", "@typescript-eslint/", "@testing-library/")):
        return "tooling"
    return None
