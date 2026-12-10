import { useEffect, useState } from 'react';
import { Link, NavLink, Outlet, useLocation } from 'react-router-dom';
import { FlaskConical, LogOut, Menu, X } from 'lucide-react';
import { useAuth } from '../core/auth';
import { Avatar } from '../pages/ProfilePage';
import { NAV_SECTIONS } from '../routes';
import { Logo, ThemeToggle } from './ui';

export default function AppShell() {
  const { user, farm, preferences, logout, savePreferences } = useAuth();
  const [navOpen, setNavOpen] = useState(false);
  const location = useLocation();

  useEffect(() => { setNavOpen(false); }, [location.pathname]);
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') setNavOpen(false); };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, []);

  const displayName = user?.full_name || [user?.first_name, user?.last_name].filter(Boolean).join(' ') || user?.phone || '';
  const isAdmin = user?.is_platform_admin ?? user?.role === 'admin';
  // Administrateur sans exploitation : seul l'espace Administration (et le profil) a un sens
  const adminOnly = isAdmin && !farm;

  return (
    <div className={`shell${navOpen ? ' nav-open' : ''}`}>
      <aside className="sidebar" aria-label="Navigation principale">
        <div className="sidebar-brand">
          <Logo size={38} />
          <div>
            <strong>Naatal <span>Agro</span></strong>
            <small>Grandes exploitations</small>
          </div>
        </div>

        <nav style={{ display: 'flex', flexDirection: 'column', gap: 2, overflowY: 'auto' }}>
          {NAV_SECTIONS.filter((s) => (adminOnly ? s.adminOnly || s.items.some((i) => i.path === '/profil') : !s.adminOnly || isAdmin)).map((section) => (
            <div key={section.title}>
              <div className="nav-section">{section.title}</div>
              {section.items.map((item) => (
                <NavLink key={item.path} to={item.path} end={item.path === '/'}
                  className={({ isActive }) => `nav-link${isActive ? ' active' : ''}`}>
                  <item.icon size={18} /> {item.label}
                </NavLink>
              ))}
            </div>
          ))}
        </nav>

        <div className="sidebar-foot">
          <div className="user-chip">
            <Link to="/profil" className="user-link" title="Profil et paramètres">
              <Avatar src={preferences.avatar} name={displayName} />
              <div className="who">
                <strong>{displayName}</strong>
                <span>{isAdmin ? 'Administrateur' : 'Exploitant'}</span>
              </div>
            </Link>
            <button className="icon-btn" onClick={logout} title="Se déconnecter" aria-label="Se déconnecter">
              <LogOut size={17} />
            </button>
          </div>
        </div>
      </aside>
      <div className="scrim" onClick={() => setNavOpen(false)} aria-hidden />

      <div className="main">
        {farm?.is_demo && (
          <div className="demo-banner" role="note">
            <FlaskConical size={16} />
            Compte de démonstration : toutes les données affichées sont fictives.
          </div>
        )}
        <header className="topbar">
          <button className="icon-btn menu-btn" onClick={() => setNavOpen((v) => !v)}
            aria-label={navOpen ? 'Fermer le menu' : 'Ouvrir le menu'} aria-expanded={navOpen}>
            {navOpen ? <X size={18} /> : <Menu size={18} />}
          </button>
          <div className="farm">
            <strong>{farm ? farm.name : 'Administration Naatal Agro'}</strong>
            <span>{farm ? farm.region || 'Région non renseignée' : 'Aucune exploitation rattachée à ce compte'}</span>
          </div>
          {farm?.is_demo && <span className="badge badge-gold">Démo</span>}
          <div className="spacer" />
          <ThemeToggle onChange={(theme) => { savePreferences({ theme }).catch(() => undefined); }} />
          <Link to="/profil" className="avatar-link" aria-label="Profil et paramètres" title="Profil et paramètres">
            <Avatar src={preferences.avatar} name={displayName} size={40} />
          </Link>
        </header>
        <main className="content">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
