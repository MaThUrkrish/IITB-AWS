/**
 * HISAAB — root component: store provider + shell (landing + app routes).
 */
import { StoreProvider } from './store.jsx'
import Shell from './Shell.jsx'

export default function App() {
  return (
    <StoreProvider>
      <Shell />
    </StoreProvider>
  )
}
