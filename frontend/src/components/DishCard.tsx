import Link from 'next/link';
import {MenuItem,formatPrice} from '@/lib/api';
export default function DishCard({item}:{item:MenuItem}) {
  return <article className="rounded-xl bg-white p-6 shadow-sm">
    <h2 className="text-xl font-semibold"><Link href={`/menu/${item.id}`}>{item.name}</Link></h2>
    <p className="mt-3">{formatPrice(item.price)}</p>
    <p className="mt-2 text-sm">{item.is_available ? 'Есть в меню' : 'Временно недоступно'}</p>
  </article>;
}
