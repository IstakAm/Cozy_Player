class PlaylistNotFoundError(Exception):
    pass


class TrackAlreadyInPlaylistError(Exception):
    pass


class TrackNotFoundError(Exception):
    pass


class TrackNotInPlaylistError(Exception):
    pass


class PlaylistOrderMismatchError(Exception):
    pass