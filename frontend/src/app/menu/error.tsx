"use client";
import {useRouter} from 'next/navigation';
import {startTransition} from 'react';
export default function ErrorPage({reset}:{error:Error;reset:()=>void}){
 const router=useRouter();
 return <main><h1>Меню временно недоступно</h1><p className="mb-5">Проверьте соединение и повторите попытку.</p><button onClick={()=>startTransition(()=>{router.refresh();reset();})}>Попробовать снова</button></main>;
}
