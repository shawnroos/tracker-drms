"""Slot order follows the eight white keys, then pitched slot 9."""
KITS = {
    '808': ([], {}),
    '909': (['Nine Punch', 'Nine Snare', 'Nine Tick', 'Nine Open', 'Bleachers',
             'Rail Bell', 'Steel Ride', 'Cross Stick', 'Nine Tom'],
            {'Drive':.35, 'Squash':.22, '3 Pan':-.2, '7 Pan':.3, 'Squash 1':.3}),
    '606': (['Dry Six', 'Six Snare', 'Six Tick', 'Six Open', 'Palm',
             'High Conga', 'Splash', 'Clave', 'Six Tom'],
            {'Decay Scale':.4, 'Drive':.17, '3 Level':.8, '6 Pan':-.3}),
    'Metal': (['Warehouse', 'Tin Snare', 'Glass Hat', 'Loose Pedal', 'Trash Lid',
               'Truck Bell', 'Dark Ride', 'Iron Bell', 'Gamelan'],
              {'Drive':.74, 'Squash':.56, '7 Pan':-.35, '8 Pan':.35, 'Volume':.38}),
    'Texture': (['Laser Kick', 'Wire Snare', 'Egg', 'Steam', 'Glitch',
                 'Yah', 'Ice Sheet', 'Socket', 'Bamboo'],
                {'Decay Scale':.54, 'Squash':.45, '5 Pan':.45, '6 Pan':-.45,
                 '4 Filter':.65, 'Volume':.42}),
}
