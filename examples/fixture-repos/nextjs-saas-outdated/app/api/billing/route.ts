import Stripe from "stripe";
import { z } from "zod";

const stripe = new Stripe(process.env.STRIPE_SECRET_KEY!, {
  apiVersion: "2022-11-15",
});

const checkoutSchema = z.object({
  priceId: z.string(),
  quantity: z.number().min(1),
});

export async function POST(request: Request) {
  const body = checkoutSchema.parse(await request.json());
  const session = await stripe.checkout.sessions.create({
    mode: "subscription",
    line_items: [{ price: body.priceId, quantity: body.quantity }],
    success_url: `${process.env.NEXT_PUBLIC_URL}/success`,
    cancel_url: `${process.env.NEXT_PUBLIC_URL}/cancel`,
  });
  return Response.json({ url: session.url });
}
