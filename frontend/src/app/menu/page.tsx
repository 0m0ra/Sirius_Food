import {getMenuItems} from '@/lib/api';
import DishCard from '@/components/DishCard';
export const dynamic = 'force-dynamic';
export const metadata = {title:'Меню', description:'Свежие блюда и цены студенческой столовой'};
export default async function MenuPage(){
 const items=await getMenuItems();
 return <main><h1>Сегодня в меню</h1><div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">{items.map(item=><DishCard key={item.id} item={item}/>)}</div>{items.length===0&&<p>Меню пока пусто.</p>}</main>;
}
