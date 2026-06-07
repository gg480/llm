import { NavLink } from 'react-router-dom'
import type { ReactNode } from 'react'

export function Layout({ children }: { children: ReactNode }) {
  const linkClass = ({ isActive }: { isActive: boolean }) =>
    `block px-4 py-2 rounded-lg transition-colors ${
      isActive ? 'bg-blue-600 text-white' : 'text-gray-300 hover:bg-gray-700'
    }`

  return (
    <div className="flex h-screen">
      <aside className="w-56 bg-gray-900 p-4 flex flex-col border-r border-gray-700">
        <h1 className="text-lg font-bold mb-6 text-white">LLM-Router</h1>
        <nav className="flex flex-col gap-1 flex-1">
          <NavLink to="/" end className={linkClass}>总览</NavLink>
          <NavLink to="/calls" className={linkClass}>调用记录</NavLink>
          <NavLink to="/costs" className={linkClass}>成本分析</NavLink>
          <NavLink to="/quality" className={linkClass}>质量评估</NavLink>
          <span className="text-gray-500 text-xs px-4 pt-4 pb-1 uppercase tracking-wider">书记员 V2</span>
          <NavLink to="/cases" className={linkClass}>案例库</NavLink>
          <NavLink to="/patterns" className={linkClass}>模式</NavLink>
          <NavLink to="/review" className={linkClass}>复盘</NavLink>
          <span className="text-gray-500 text-xs px-4 pt-4 pb-1 uppercase tracking-wider">路由管理</span>
          <NavLink to="/routing" className={linkClass}>路由详情</NavLink>
          <span className="text-gray-500 text-xs px-4 pt-4 pb-1 uppercase tracking-wider">项目管理</span>
          <NavLink to="/projects" className={linkClass}>项目管理</NavLink>
          <span className="text-gray-500 text-xs px-4 pt-4 pb-1 uppercase tracking-wider">多项目管理</span>
          <NavLink to="/mip" className={linkClass}>MIP 管理</NavLink>
        </nav>
        <NavLink to="/settings" className="block px-4 py-2 rounded-lg transition-colors text-gray-400 hover:text-white hover:bg-gray-800 text-sm mt-auto">
          设置
        </NavLink>
      </aside>
      <main className="flex-1 overflow-auto p-6">{children}</main>
    </div>
  )
}
