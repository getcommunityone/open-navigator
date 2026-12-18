/**
 * Following lists (Leaders / Charities / Tags) — used under Settings → Person (#674).
 * Moved from Profile so following is managed in Settings tabs.
 * Email (#3578): the reader's email settings sit above the tabs, and followed topics have their own tab, each with its
 * alerts switch. Texts (#3783) sit below email, off by default.
 */
import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Tab } from '@headlessui/react'
import {
  UserIcon,
  BuildingLibraryIcon,
  HeartIcon,
  MapPinIcon,
  BellIcon,
} from '@heroicons/react/24/outline'
import { Link } from 'react-router-dom'
import api from '../../lib/api'
import FollowButton from '../FollowButton'
import FollowTargetButton from '../FollowTargetButton'
import WeeklyEmailSwitch from '../WeeklyEmailSwitch'
import TopicAlertSwitch, { FollowAPlaceHint } from '../TopicAlertSwitch'
import EmailPrefsPanel from './EmailPrefsPanel'
import TextAlertsPanel from './TextAlertsPanel'
import { fetchMyFollows, followKeys, type FollowItem } from '../../lib/follows'

interface Organization {
  master_org_id: string
  name: string
  description?: string
  logo_url?: string
  org_type?: string
  city?: string
  state?: string
  follower_count: number
  is_verified?: boolean
}

interface Tag {
  tag_id: string
  label?: string
  description?: string
  category?: string
  breadcrumb?: string
  follower_count: number
}

function classNames(...classes: string[]) {
  return classes.filter(Boolean).join(' ')
}

export default function SettingsFollowing() {
  const [selectedTab, setSelectedTab] = useState(0)

  // Leaders and places come from the follows API (#3569); /social/following/leaders never existed.
  const { data: leadersFollowing } = useQuery<FollowItem[]>({
    queryKey: followKeys.list('leader'),
    queryFn: () => fetchMyFollows('leader'),
  })

  const { data: placesFollowing } = useQuery<FollowItem[]>({
    queryKey: followKeys.list('place'),
    queryFn: () => fetchMyFollows('place'),
  })

  const { data: topicsFollowing } = useQuery<FollowItem[]>({
    queryKey: followKeys.list('topic'),
    queryFn: () => fetchMyFollows('topic'),
  })

  const { data: orgsFollowing } = useQuery<Organization[]>({
    queryKey: ['following', 'organizations'],
    queryFn: async () => (await api.get('/social/following/organizations')).data,
  })

  const { data: tagsFollowing } = useQuery<Tag[]>({
    queryKey: ['following', 'tags'],
    queryFn: async () => (await api.get('/social/following/tags')).data,
  })

  const tabCls = ({ selected }: { selected: boolean }) =>
    classNames(
      'px-3 py-2 font-medium text-sm border-b-2 transition-colors whitespace-nowrap',
      selected
        ? 'border-[#354F52] text-[#354F52]'
        : 'border-transparent text-gray-500 hover:text-gray-700',
    )

  return (
    <div>
      <h2 className="text-lg font-semibold text-gray-900 mb-1">Following</h2>
      <p className="text-sm text-gray-500 mb-4">
        Places, topics, leaders, charities and tags you follow
      </p>

      <EmailPrefsPanel />
      <TextAlertsPanel />

      <Tab.Group selectedIndex={selectedTab} onChange={setSelectedTab}>
        <Tab.List className="flex gap-1 border-b border-gray-200 mb-4 overflow-x-auto">
          <Tab className={tabCls}>
            <span className="inline-flex items-center gap-1.5">
              <MapPinIcon className="h-4 w-4" />
              Places ({placesFollowing?.length ?? 0})
            </span>
          </Tab>
          <Tab className={tabCls}>
            <span className="inline-flex items-center gap-1.5">
              <BellIcon className="h-4 w-4" />
              Topics ({topicsFollowing?.length ?? 0})
            </span>
          </Tab>
          <Tab className={tabCls}>
            <span className="inline-flex items-center gap-1.5">
              <UserIcon className="h-4 w-4" />
              Leaders ({leadersFollowing?.length ?? 0})
            </span>
          </Tab>
          <Tab className={tabCls}>
            <span className="inline-flex items-center gap-1.5">
              <BuildingLibraryIcon className="h-4 w-4" />
              Charities ({orgsFollowing?.length ?? 0})
            </span>
          </Tab>
          <Tab className={tabCls}>
            <span className="inline-flex items-center gap-1.5">
              <HeartIcon className="h-4 w-4" />
              Tags ({tagsFollowing?.length ?? 0})
            </span>
          </Tab>
        </Tab.List>

        <Tab.Panels>
          <Tab.Panel>
            <FollowList
              items={placesFollowing}
              targetType="place"
              icon={<MapPinIcon className="h-12 w-12 mx-auto text-gray-300 mb-3" />}
              message="You're not following any places yet"
              href="/jurisdictions"
              linkLabel="Find your place →"
            />
          </Tab.Panel>

          <Tab.Panel>
            {topicsFollowing?.some((t) => t.notify) && <FollowAPlaceHint />}
            <FollowList
              items={topicsFollowing}
              targetType="topic"
              icon={<BellIcon className="h-12 w-12 mx-auto text-gray-300 mb-3" />}
              message="You're not following any topics yet"
              href="/stories"
              linkLabel="Find topics to follow →"
            />
          </Tab.Panel>

          <Tab.Panel>
            <FollowList
              items={leadersFollowing}
              targetType="leader"
              icon={<UserIcon className="h-12 w-12 mx-auto text-gray-300 mb-3" />}
              message="You're not following any leaders yet"
              href="/people"
              linkLabel="Find leaders to follow →"
            />
          </Tab.Panel>

          <Tab.Panel>
            {!orgsFollowing?.length ? (
              <Empty
                icon={<BuildingLibraryIcon className="h-12 w-12 mx-auto text-gray-300 mb-3" />}
                message="You're not following any charities yet"
                href="/nonprofits"
                linkLabel="Find charities to follow →"
              />
            ) : (
              <div className="grid grid-cols-1 gap-3">
                {orgsFollowing.map((org) => (
                  <div
                    key={org.master_org_id}
                    className="flex items-start gap-3 p-3 border border-gray-200 rounded-lg"
                  >
                    {org.logo_url ? (
                      <img
                        src={org.logo_url}
                        alt={org.name}
                        className="h-12 w-12 rounded object-contain"
                      />
                    ) : (
                      <div
                        className="h-12 w-12 rounded flex items-center justify-center text-white font-bold"
                        style={{ backgroundColor: '#52796F' }}
                      >
                        {org.name.charAt(0)}
                      </div>
                    )}
                    <div className="flex-1 min-w-0">
                      <h3 className="font-semibold text-sm" style={{ color: '#354F52' }}>
                        {org.name}
                      </h3>
                      {org.description && (
                        <p className="text-xs text-gray-600 line-clamp-2">{org.description}</p>
                      )}
                    </div>
                    <FollowButton
                      type="organization"
                      id={org.master_org_id}
                      initialFollowing={true}
                      initialCount={org.follower_count}
                      showCount={false}
                      compact={true}
                    />
                  </div>
                ))}
              </div>
            )}
          </Tab.Panel>

          <Tab.Panel>
            {!tagsFollowing?.length ? (
              <Empty
                icon={<HeartIcon className="h-12 w-12 mx-auto text-gray-300 mb-3" />}
                message="You're not following any tags yet"
                href="/"
                linkLabel="Explore tags →"
              />
            ) : (
              <div className="grid grid-cols-1 gap-3">
                {tagsFollowing.map((tag) => (
                  <div
                    key={tag.tag_id}
                    className="flex items-start justify-between gap-3 p-3 border border-gray-200 rounded-lg"
                  >
                    <div className="min-w-0">
                      <h3 className="font-semibold text-sm" style={{ color: '#354F52' }}>
                        {tag.label || tag.tag_id}
                      </h3>
                      {tag.breadcrumb && (
                        <p className="text-xs text-gray-500">{tag.breadcrumb}</p>
                      )}
                    </div>
                    <FollowButton
                      type="tag"
                      id={tag.tag_id}
                      initialFollowing={true}
                      initialCount={tag.follower_count}
                      showCount={false}
                      compact={true}
                    />
                  </div>
                ))}
              </div>
            )}
          </Tab.Panel>
        </Tab.Panels>
      </Tab.Group>
    </div>
  )
}

function Empty({
  icon,
  message,
  href,
  linkLabel,
}: {
  icon: React.ReactNode
  message: string
  href: string
  linkLabel: string
}) {
  return (
    <div className="text-center py-8">
      {icon}
      <p className="text-sm text-gray-500">{message}</p>
      <a href={href} className="inline-block mt-3 text-sm font-medium text-teal-800 hover:underline">
        {linkLabel}
      </a>
    </div>
  )
}

/** Followed places, topics or leaders (#3569): name, link, and an Unfollow button; no counts. A place also has its
 * weekly email switch (#3577), and a topic its alerts switch (#3578), each with the setting from the list (off for a
 * follow made before that email existed). */
function FollowList({
  items,
  targetType,
  icon,
  message,
  href,
  linkLabel,
}: {
  items: FollowItem[] | undefined
  targetType: 'place' | 'topic' | 'leader'
  icon: React.ReactNode
  message: string
  href: string
  linkLabel: string
}) {
  if (!items?.length) return <Empty icon={icon} message={message} href={href} linkLabel={linkLabel} />
  return (
    <div className="grid grid-cols-1 gap-3">
      {items.map((item) => (
        <div
          key={`${item.target_type}:${item.target_id}`}
          className="flex items-start justify-between gap-3 p-3 border border-gray-200 rounded-lg"
        >
          <div className="min-w-0 flex flex-col gap-2">
            {item.url ? (
              <Link to={item.url} className="font-semibold text-sm hover:underline" style={{ color: '#354F52' }}>
                {item.label || item.target_id}
              </Link>
            ) : (
              <span className="font-semibold text-sm text-gray-500">{item.label || 'No longer listed'}</span>
            )}
            {targetType === 'place' && <WeeklyEmailSwitch targetId={item.target_id} name={item.label} on={item.notify} />}
            {targetType === 'topic' && (
              <TopicAlertSwitch targetId={item.target_id} name={item.label} on={item.notify} placeHint={false} />
            )}
          </div>
          <FollowTargetButton
            targetType={targetType}
            targetId={item.target_id}
            name={item.label}
            following
            showCount={false}
            compact
            emailSwitch={false}
          />
        </div>
      ))}
    </div>
  )
}
