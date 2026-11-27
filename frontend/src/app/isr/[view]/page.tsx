import {getMenuItems} from '@/lib/api';
import DishCard from '@/components/DishCard';
export const revalidate=60;
// Dynamic rendering on first request allows the Docker image to build without an API.
// This parameterized sibling is exposed through the rewrite in next.config.mjs.
export default async function Page(){
 const items=await getMenuItems(true);
 return <main><h1>Меню · ISR</h1><div className="grid gap-5 sm:grid-cols-2">{items.map(item=><DishCard key={item.id} item={item}/>)}</div></main>;
}

export function generateStaticParams(){return [];}
export const dynamicParams=true;
