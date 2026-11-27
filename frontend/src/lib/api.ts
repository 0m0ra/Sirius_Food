export type MenuItem = {id:number; name:string; price:string; category_id:number; is_available:boolean};
const base = process.env.API_URL ?? 'http://127.0.0.1:8000';
export async function getMenuItems(isr = false): Promise<MenuItem[]> {
  const response = await fetch(`${base}/menu/items`, isr ? {next:{revalidate:60}} : {cache:'no-store'});
  if (!response.ok) throw new Error('Не удалось загрузить меню');
  return response.json();
}
export async function getMenuItem(id:string): Promise<MenuItem | null> {
  const response = await fetch(`${base}/menu/items/${encodeURIComponent(id)}`, {cache:'no-store'});
  if(response.status === 404) return null;
  if(!response.ok) throw new Error('Не удалось загрузить блюдо');
  return response.json();
}
export function formatPrice(value:string) {
  return new Intl.NumberFormat('ru-RU',{style:'currency',currency:'RUB'}).format(Number(value));
}
