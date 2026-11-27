import type {Metadata} from 'next';
import {notFound} from 'next/navigation';
import {getMenuItem,formatPrice} from '@/lib/api';
type Props={params:Promise<{id:string}>};
export async function generateMetadata({params}:Props):Promise<Metadata>{
 const {id}=await params; const item=await getMenuItem(id);
 if(!item)return {title:'Блюдо не найдено'};
 return {title:item.name,description:`${item.name} — ${formatPrice(item.price)}`,openGraph:{title:item.name,description:'Меню Сириус.Еды',type:'website'}};
}
export default async function DishPage({params}:Props){
 const {id}=await params; const item=await getMenuItem(id);
 if(!item)notFound();
 return <main><h1>{item.name}</h1><p className="text-2xl">{formatPrice(item.price)}</p><p className="mt-4">{item.is_available?'Можно заказать в столовой':'Временно недоступно'}</p></main>;
}
