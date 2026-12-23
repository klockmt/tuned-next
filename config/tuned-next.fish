# One command per power mode. polkit lets the local session switch; others, such as SSH, need sudo.
function ultra-saver --description 'Power mode: most economical'
    tuned-adm profile Ultra-Saver; or sudo tuned-adm profile Ultra-Saver
end

function balanced --description 'Power mode: everyday use'
    tuned-adm profile Balanced; or sudo tuned-adm profile Balanced
end

function gaming --description 'Power mode: low latency for games'
    tuned-adm profile Gaming-mode; or sudo tuned-adm profile Gaming-mode
end

function kernel-comp --description 'Power mode: maximum throughput for compiling'
    tuned-adm profile Kernel-comp; or sudo tuned-adm profile Kernel-comp
end
