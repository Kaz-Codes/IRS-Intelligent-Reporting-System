import { Navigate } from 'react-router-dom'
import { useAuth } from './AuthContext'
import { defaultPathForUser } from '@/lib/pages'


export function RootRedirect() {
  const { user } = useAuth()
  return <Navigate to={user ? defaultPathForUser(user) : '/login'} replace />
}
