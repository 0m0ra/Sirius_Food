import type {Metadata} from 'next';
import Link from 'next/link';
import './globals.css';
export const metadata:Metadata = {title:{default:'Сириус.Еда',template:'%s | Сириус.Еда'},description:'Меню студенческой столовой'};
export default function RootLayout({children}:{children:React.ReactNode}) {
 return <html lang="ru"><body><nav className="flex gap-5 p-5 bg-white"><Link href="/menu">Меню</Link><Link href="/menu-isr">ISR</Link><Link href="/menu-csr">CSR</Link></nav>{children}</body></html>;
}
