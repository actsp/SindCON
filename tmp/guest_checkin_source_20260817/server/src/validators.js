import { z } from 'zod';

const base64Image = z
  .string()
  .startsWith('data:image/')
  .refine((value) => value.includes(';base64,'), 'Foto deve estar em Base64.');

export const guestSchema = z.object({
  name: z.string().trim().min(3).max(120),
  email: z.string().trim().email().max(160),
  cpf: z.string().trim().regex(/^\d{3}\.?\d{3}\.?\d{3}-?\d{2}$/),
  photo: base64Image,
});

export function normalizeCpf(cpf) {
  return cpf.replace(/\D/g, '');
}
